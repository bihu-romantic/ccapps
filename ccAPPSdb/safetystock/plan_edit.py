"""Inventory UI edits: authorization and atomic persistence around native resizing."""
from datetime import datetime,date,timedelta
from decimal import Decimal,InvalidOperation
import hashlib
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.contenttypes.models import ContentType
from django.db import transaction, DataError, connections
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from ccAPPSdb.common.models import Comment
from ccAPPSdb.common.report import getCurrentDate
from ccAPPSdb.input.models import Buffer,OperationPlan,OperationPlanMaterial,OperationPlanResource

PERMISSIONS={'PO':'input.change_purchaseorder','DO':'input.change_distributionorder','MO':'input.change_manufacturingorder','DLVR':'input.change_demand'}
ROOT=Path(__file__).resolve().parents[2]
logger=logging.getLogger(__name__)


def root_plan(plan):
    visited=set()
    while plan.owner_id:
        if plan.reference in visited:raise ValueError('计划父子关系存在循环')
        visited.add(plan.reference);plan=plan.owner
    return plan


def token(plan):
    values=[plan.reference,str(plan.quantity),plan.status,str(plan.startdate),str(plan.enddate),str(plan.lastmodified)]
    return hashlib.sha256(json.dumps(values).encode()).hexdigest()


def edit_metadata(plan):
    if not isinstance(plan,OperationPlan):return {}
    target=root_plan(plan)
    if target.type not in PERMISSIONS or target.status!='proposed' or plan.status!='proposed':return {}
    return {'edit_reference':target.reference,'edit_quantity':str(target.quantity),'edit_token':token(target),'edit_type':target.type}


def _quantity(value):
    try:q=Decimal(str(value))
    except (ValueError,InvalidOperation):raise ValueError('请输入有效的建议数量')
    if not q.is_finite() or q<0 or q>=Decimal('1000000000000') or q.as_tuple().exponent < -8:
        raise ValueError('建议数量须为非负数，最多8位小数且不超过12位整数')
    return q


def _resize(database,updates,creation=None):
    env=dict(os.environ)
    env['LD_LIBRARY_PATH']=str(ROOT/'bin')+':/home/c/.local/lib/ccapps:'+str(ROOT/'third_party/or-tools/lib')+':'+env.get('LD_LIBRARY_PATH','')
    finished=subprocess.run([sys.executable,str(ROOT/'scripts/inventory_plan_edit_worker.py')],
        input=json.dumps({'database':database,'updates':updates,'create':creation}),text=True,capture_output=True,env=env,cwd=ROOT,timeout=90)
    result=next((line[len('CCAPPS_EDIT_RESULT='):] for line in reversed(finished.stdout.splitlines()) if line.startswith('CCAPPS_EDIT_RESULT=')),None)
    if result is None:raise ValueError('计划调整未完成，请稍后重试')
    payload=json.loads(result)
    if not payload.get('ok'):raise ValueError(payload.get('error','计划调整失败'))
    return payload['result']


def save_quantities(database,user,body):
    if not user.has_perm('safetystock.view_inventoryresult'):raise PermissionError('没有查看库存管理的权限')
    try:day=date.fromisoformat(body['day']);buffer_id=int(body['buffer_id']);updates=body['updates']
    except (ValueError,KeyError,TypeError):raise ValueError('请选择有效的库存点、日期和建议计划')
    if day != getCurrentDate(database).date():
        raise ValueError('只允许修改计划当天的建议量，其他日期只读')
    if not isinstance(updates,list) or not 1<=len(updates)<=50:raise ValueError('一次可修改1至50条建议计划')
    direction=body.get('direction')
    if direction not in ('in','out'):raise ValueError('无效的出入库方向')
    refs=[str(r.get('reference','')) for r in updates if isinstance(r,dict)]
    if len(refs)!=len(updates) or len(set(refs))!=len(refs):raise ValueError('建议计划重复或无效')
    with transaction.atomic(using=database):
        buffer=Buffer.objects.using(database).get(pk=buffer_id)
        flows=OperationPlanMaterial.objects.using(database).filter(item_id=buffer.item_id,location_id=buffer.location_id,
            flowdate__gte=datetime.combine(day,datetime.min.time()),flowdate__lt=datetime.combine(day+timedelta(days=1),datetime.min.time()))
        flows=flows.filter(quantity__gt=0) if direction=='in' else flows.filter(quantity__lt=0)
        eligible={root_plan(f.operationplan).reference for f in flows.select_related('operationplan__owner') if f.operationplan.status=='proposed'}
        if not set(refs)<=eligible:raise ValueError('该建议单不属于当前库存点和日期，请刷新后重试')
        locked={p.reference:p for p in OperationPlan.objects.using(database).select_for_update().filter(reference__in=refs).order_by('reference')}
        native_updates=[]
        for row in updates:
            plan=locked.get(str(row['reference']))
            if not plan or plan.status!='proposed' or plan.type not in PERMISSIONS or plan.owner_id:
                raise ValueError('只能修改未确认的建议供应单')
            if not user.has_perm(PERMISSIONS[plan.type]):raise PermissionError('没有修改该类供应计划的权限')
            if row.get('token')!=token(plan):raise RuntimeError('计划已被修改，请刷新后再保存')
            native_updates.append({'reference':plan.reference,'quantity':str(_quantity(row.get('quantity'))),'old_quantity':str(plan.quantity)})
            if row.get('flow_id') is not None:
                flow=flows.select_related('operationplan__owner').filter(pk=row['flow_id']).first()
                if not flow or root_plan(flow.operationplan).reference!=plan.reference:
                    raise ValueError('出入库流水已变化，请重新打开调整页面')
                if flow.status in ('confirmed','closed') or flow.operationplan.status!='proposed':
                    raise ValueError('已确认或已完成的流水不能修改')
                native_updates[-1]['flow']={'reference':flow.operationplan_id,'item':flow.item_id,'location':flow.location_id,
                    'date':flow.flowdate.isoformat(),'old_quantity':str(flow.quantity),
                    'quantity':str(_quantity(row.get('quantity')) if flow.quantity>0 else -_quantity(row.get('quantity')))}

        descendants=set(refs)
        while True:
            children=set(OperationPlan.objects.using(database).filter(owner_id__in=descendants).values_list('reference',flat=True))
            if children<=descendants:break
            descendants|=children
        children=list(OperationPlan.objects.using(database).select_for_update().filter(reference__in=descendants).order_by('reference'))
        if any(p.status!='proposed' for p in children):raise ValueError('计划已确认，不能修改建议数量')
        result=_resize(database,native_updates)
        changed=[row['reference'] for row in result['plans']]
        if set(changed)!=descendants:raise ValueError('计划结构已变化，请刷新后再保存')
        now=timezone.now()
        for row in result['plans']:
            OperationPlan.objects.using(database).filter(reference=row['reference']).update(quantity=row['quantity'],startdate=row['startdate'],enddate=row['enddate'],plan=row['plan'],lastmodified=now)
        OperationPlanMaterial.objects.using(database).filter(operationplan_id__in=changed).delete()
        OperationPlanResource.objects.using(database).filter(operationplan_id__in=changed).delete()
        OperationPlanMaterial.objects.using(database).bulk_create([OperationPlanMaterial(**row) for row in result['materials']])
        OperationPlanResource.objects.using(database).bulk_create([OperationPlanResource(**row) for row in result['resources']])
        ct=ContentType.objects.db_manager(database).get_for_model(Buffer)
        text='；'.join(f"建议单 {row['reference']}：{row['old_quantity']} → {result['quantities'][row['reference']]}" for row in native_updates)
        Comment.objects.using(database).create(content_type=ct,object_pk=str(buffer.pk),object_repr=str(buffer)[:200],type='change',user_id=user.pk,comment=text)
    return result['quantities']


def create_quantity(database,user,body):
    from .flow_routes import configured_flow_routes
    if not user.has_perm('safetystock.view_inventoryresult'):
        raise PermissionError('没有查看库存管理的权限')
    try:
        day=date.fromisoformat(body['day']);buffer_id=int(body['buffer_id'])
        route=body['create'];quantity=_quantity(body['quantity'])
    except (KeyError,TypeError,ValueError):raise ValueError('请输入有效的流向和数量')
    current=getCurrentDate(database)
    if day!=current.date():raise ValueError('只允许修改计划当天的出入库')
    if quantity<=0:raise ValueError('新增计划数量必须大于0')
    with transaction.atomic(using=database):
        buffer=Buffer.objects.using(database).select_for_update().get(pk=buffer_id)
        allowed=configured_flow_routes(database,[buffer],current)[buffer.pk]
        selected=next((p for p in allowed if p==route),None)
        if selected is None:raise ValueError('该流向未配置或已经失效，请刷新')
        kind=selected['type']
        add_permission=PERMISSIONS[kind].replace('.change_','.add_')
        if not user.has_perm(PERMISSIONS[kind]) or not user.has_perm(add_permission):
            raise PermissionError('没有新增该类计划单的权限')
        existing=OperationPlanMaterial.objects.using(database).filter(item_id=buffer.item_id,location_id=buffer.location_id,
            flowdate__gte=datetime.combine(day,datetime.min.time()),flowdate__lt=datetime.combine(day+timedelta(days=1),datetime.min.time()))
        existing=existing.filter(quantity__gt=0) if selected['incoming'] else existing.filter(quantity__lt=0)
        if kind=='PO':existing=existing.filter(operationplan__type='PO',operationplan__supplier_id=selected['origin'])
        elif kind=='DO':existing=existing.filter(operationplan__type='DO',operationplan__origin_id=selected['origin'],operationplan__destination_id=selected['destination'])
        else:existing=existing.filter(operationplan__operation_id=selected['origin'] if selected['incoming'] else selected['destination'])
        if existing.exists():raise RuntimeError('该流向当天已有流水，请刷新后修改原计划')
        # Match the numeric references allocated by the native plan loader.
        with connections[database].cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(%s)", [0x494E56524546])
            cursor.execute("select coalesce(max(reference::numeric),0) from operationplan where reference ~ '^[0-9]+$'")
            reference=str(int(cursor.fetchone()[0])+1)
        creation={**selected,'reference':reference,'item':buffer.item_id,'location':buffer.location_id,
                  'quantity':str(quantity),'date':current.isoformat(),
                  'operation':selected['origin'] if selected['incoming'] else selected['destination']}
        result=_resize(database,[],creation)
        # Root plans must precede their children for owner foreign keys.
        pending={p['reference']:p for p in result['plans']}
        while pending:
            ready=[p for p in pending.values() if not p.get('owner_id') or p['owner_id'] not in pending]
            if not ready:raise ValueError('新计划的父子结构无效')
            for plan in ready:
                OperationPlan.objects.using(database).create(**plan)
                del pending[plan['reference']]
        OperationPlanMaterial.objects.using(database).bulk_create([OperationPlanMaterial(**p) for p in result['materials']])
        OperationPlanResource.objects.using(database).bulk_create([OperationPlanResource(**p) for p in result['resources']])
        ct=ContentType.objects.db_manager(database).get_for_model(Buffer)
        Comment.objects.using(database).create(content_type=ct,object_pk=str(buffer.pk),object_repr=str(buffer)[:200],
            type='change',user_id=user.pk,comment=f"新增当天出入库计划 {reference}：{selected['origin']} → {selected['destination']}，数量 {result['quantities'][reference]}")
        return result['quantities']


@staff_member_required
@require_POST
def inventory_plan_quantity(request):
    try:
        body=json.loads(request.body)
        if not isinstance(body,dict):raise ValueError('无效的保存请求')
        quantities=(create_quantity(request.database,request.user,body) if body.get('create') else save_quantities(request.database,request.user,body))
        from .models import InventoryResult
        from .views import dashboard_data
        try:
            dashboard=dashboard_data(request.database,list(InventoryResult.objects.using(request.database).select_related('buffer__item','buffer__location')))
            warning=''
        except Exception:
            logger.exception('Suggestion quantities saved, but inventory refresh failed')
            dashboard=None
            warning='建议数量已保存，页面数据暂未刷新，请重新打开库存页面核对。'
        return JsonResponse({'ok':True,'quantities':quantities,'dashboard':dashboard,'refresh_warning':warning})
    except PermissionError as exc:return JsonResponse({'error':str(exc)},status=403)
    except RuntimeError as exc:return JsonResponse({'error':str(exc)},status=409)
    except DataError:return JsonResponse({'error':'调整后的计划或物料数量超出允许范围'},status=400)
    except (ValueError,TypeError,KeyError,Buffer.DoesNotExist,subprocess.TimeoutExpired) as exc:
        return JsonResponse({'error':str(exc) or '保存失败'},status=400)

"""Read-only isolated native resizing of proposed supplies; never exports DB."""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','ccAPPSdb.settings')
for flag in ('supply','fcst','inventorypolicy','quote'):
    os.environ.pop(flag,None)
os.environ['loadplan']='1';os.environ['nowebservice']='1'
import django
django.setup()
import ccAPPS
from ccAPPSdb.common.commands import PlanTaskRegistry
from ccAPPSdb.common.middleware import _thread_locals
from ccAPPSdb.output.commands import ExportOperationPlans


def run(payload):
    database=payload['database'];_thread_locals.database=database
    PlanTaskRegistry.autodiscover()
    PlanTaskRegistry.arguments={'database':database,'cluster':-1,'export':False}
    allowed={90,90.25,90.5,91,92,93,94,94.5,95,96,97,97.5,98,99,100,101,102,104,105,105.5,106,107,107.5,108,109,150}
    for step in PlanTaskRegistry.reg.steps:
        if step.sequence in allowed and step.getWeight(database=database,cluster=-1)>0:
            step.run(database=database,cluster=-1)
    def core(p):return (float(p.quantity),str(p.start),str(p.end),p.status,p.owner.reference if p.owner else None)
    before={p.reference:core(p) for p in ccAPPS.operationplans()}
    selected=[];allowed_refs=set()
    def descendants(p):
        allowed_refs.add(p.reference)
        for child in p.operationplans:descendants(child)
    creation=payload.get('create')
    if creation:
        from datetime import datetime
        kwargs={'reference':creation['reference'],'ordertype':creation['type'],'quantity':1,'status':'proposed','action':'A'}
        if creation['type'] in ('PO','DO'):
            kwargs.update(item=ccAPPS.item(name=creation['item'],action='C'),
                          location=ccAPPS.location(name=creation['destination'],action='C'))
            if creation['type']=='PO':kwargs['supplier']=ccAPPS.supplier(name=creation['origin'],action='C')
            else:kwargs['origin']=ccAPPS.location(name=creation['origin'],action='C')
        else:
            kwargs['operation']=ccAPPS.operation(name=creation['operation'],action='C')
        kwargs['end']=datetime.fromisoformat(creation['date'])
        p=ccAPPS.operationplan(**kwargs)
        descendants(p)
        candidates=[f for ref in allowed_refs for f in ccAPPS.operationplan(reference=ref,action='C').flowplans
                    if f.buffer.item.name==creation['item'] and f.buffer.location.name==creation['location']
                    and (f.quantity>0)==creation['incoming']]
        if len(candidates)!=1:raise ValueError('无法唯一匹配新计划的出入库流向')
        f=candidates[0]
        f.quantity=float(creation['quantity']) if creation['incoming'] else -float(creation['quantity'])
        if creation['incoming']:p.end=datetime.fromisoformat(creation['date'])
        else:p.start=datetime.fromisoformat(creation['date'])
        selected.append((p,{'quantity':creation['quantity']}))
    for row in payload.get('updates',[]):
        p=ccAPPS.operationplan(reference=row['reference'],action='C')
        if p.status!='proposed' or p.owner:
            raise ValueError('只能修改未确认的顶层建议供应单')
        if abs(float(p.quantity)-float(row['old_quantity']))>1e-6:
            raise ValueError('已保存数量与当前批量规则不一致，请先重新生成供应计划')
        descendants(p);selected.append((p,row))
    for ref in allowed_refs:
        p=ccAPPS.operationplan(reference=ref,action='C')
        if p.status!='proposed':raise ValueError('供应单包含已确认或已批准工序，不能从这里修改')
    for p,row in selected:
        end=p.end
        if row.get('flow'):
            target=row['flow']
            owner=ccAPPS.operationplan(reference=target['reference'],action='C')
            matches=[f for f in owner.flowplans if f.buffer.item.name==target['item'] and f.buffer.location.name==target['location']
                     and str(f.date).replace(' ','T')==target['date'].replace(' ','T')
                     and abs(float(f.quantity)-float(target['old_quantity']))<1e-6]
            if len(matches)!=1:raise ValueError('无法唯一匹配出入库流水，请重新生成计划后重试')
            matches[0].quantity=float(target['quantity'])
        else:
            p.quantity=float(row['quantity'])
        p.end=end
    after={p.reference:core(p) for p in ccAPPS.operationplans()}
    if (set(after)-allowed_refs)!=(set(before)-allowed_refs):raise ValueError('数量修改改变了计划结构，请在计划编辑器处理')
    if any(after.get(ref)!=value for ref,value in before.items() if ref not in allowed_refs):
        raise ValueError('修改影响了其他计划，已拒绝保存')
    headers=[];materials=[];resources=[]
    for ref in sorted(allowed_refs):
        p=ccAPPS.operationplan(reference=ref,action='C')
        headers.append({'reference':ref,'quantity':float(p.quantity),'startdate':str(p.start),'enddate':str(p.end),
                        'status':p.status,'plan':json.loads(ExportOperationPlans.getPegging(p).replace(chr(92)*2,chr(92)))})
        for f in p.flowplans:
            if not f.quantity:continue
            materials.append({'operationplan_id':ref,'item_id':f.buffer.item.name,'location_id':f.buffer.location.name,
                'quantity':float(f.quantity),'flowdate':str(f.date),'onhand':float(f.onhand),'minimum':float(f.minimum),'status':f.status})
        seen=set()
        for load in p.loadplans:
            if load.quantity<0 and load.resource.name not in seen:
                seen.add(load.resource.name)
                resources.append({'operationplan_id':ref,'resource_id':load.resource.name,'quantity':float(-load.quantity),'setup':load.setup or '', 'status':load.status})
    if creation:
        for header in headers:
            p=ccAPPS.operationplan(reference=header['reference'],action='C')
            header['type']=creation['type'] if not p.owner else 'WO'
            header['owner_id']=p.owner.reference if p.owner else None
            if creation['type'] in ('PO','DO'):
                header.update(item_id=creation['item'],location_id=creation['destination'] if creation['type']=='PO' else None,
                              supplier_id=creation['origin'] if creation['type']=='PO' else None,
                              origin_id=creation['origin'] if creation['type']=='DO' else None,
                              destination_id=creation['destination'] if creation['type']=='DO' else None)
            else:
                header.update(operation_id=p.operation.name,location_id=p.operation.location.name if p.operation.location else None,
                              item_id=p.operation.item.name if p.operation.item else None)
    quantities={p.reference:float(p.quantity) for p,_ in selected}
    for p,row in selected:
        if row.get('flow'):
            target=row['flow']
            matching=[f for f in materials if f['operationplan_id']==target['reference'] and f['item_id']==target['item']
                      and f['location_id']==target['location'] and (f['quantity']>0)==(float(target['old_quantity'])>0)]
            if len(matching)>1:raise ValueError('调整后的流水无法唯一匹配')
            quantities[p.reference]=abs(matching[0]['quantity']) if matching else 0
    if creation:
        matches=[f for f in materials if f['item_id']==creation['item'] and f['location_id']==creation['location']
                 and (f['quantity']>0)==creation['incoming']]
        if len(matches)!=1:raise ValueError('新计划流水不唯一')
        if matches[0]['flowdate'][:10]!=creation['date'][:10]:
            raise ValueError('批量或工作日历使流水移出计划当天，不能从此处新增')
        quantities[creation['reference']]=abs(matches[0]['quantity'])
    return {'plans':headers,'materials':materials,'resources':resources,
            'quantities':quantities}


if __name__=='__main__':
    try:
        result=run(json.load(sys.stdin))
        print('CCAPPS_EDIT_RESULT='+json.dumps({'ok':True,'result':result},ensure_ascii=False))
    except Exception as exc:
        print('CCAPPS_EDIT_RESULT='+json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False))
        sys.exit(1)

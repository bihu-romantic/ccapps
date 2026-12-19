"""Scenario-specific business workspace availability, independent of data and permissions."""
import json
from django.contrib.admin.views.decorators import staff_member_required
from django.db import connections, transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from ccAPPSdb.common.models import Parameter

PARAMETER = 'assistant.workspace.enabled_features'
FEATURES = {
    'quote': '智能报价',
    'forecast': '需求预测',
    'inventory': '库存管理',
    'distribution': '供应链优化',
    'supply': '生产计划',
    'schedule': '排产调度',
}
DESCRIPTION = '当前场景工作台启用的业务功能；使用功能标识的列表配置。未配置时全部启用，不改变业务数据或用户权限。'


def validate_features(value):
    if not isinstance(value,list) or any(not isinstance(v,str) or v not in FEATURES for v in value):
        raise ValueError('请选择有效的场景功能')
    if len(value)!=len(set(value)):
        raise ValueError('场景功能不能重复')
    return [key for key in FEATURES if key in value]


def enabled_features(database):
    raw=Parameter.getValue(PARAMETER,database,None)
    if raw is None:return list(FEATURES)
    try:return validate_features(json.loads(raw))
    except (ValueError,TypeError):
        # Keep the workspace accessible so an administrator can repair a bad value.
        return list(FEATURES)


@staff_member_required
@require_http_methods(['GET','POST'])
def configuration(request):
    if not request.user.has_perm('common.change_parameter'):
        return JsonResponse({'error':'没有配置场景功能的权限'},status=403)
    if request.method=='GET':
        param=Parameter.objects.using(request.database).filter(pk=PARAMETER).first()
        return JsonResponse({'scenario':request.database,'enabled':enabled_features(request.database),
                             'revision':param.value if param else None})
    try:
        body=json.loads(request.body)
        if not isinstance(body,dict) or set(body)-{'enabled','revision'}:
            raise ValueError('无效的场景配置')
        selected=validate_features(body.get('enabled'))
        with transaction.atomic(using=request.database):
            with connections[request.database].cursor() as cursor:
                cursor.execute('select pg_advisory_xact_lock(%s)',[0x534346454154])
            param=Parameter.objects.using(request.database).select_for_update().filter(pk=PARAMETER).first()
            if body.get('revision')!=(param.value if param else None):
                return JsonResponse({'error':'场景配置已被修改，请关闭后重新打开配置'},status=409)
            Parameter.objects.using(request.database).update_or_create(
                name=PARAMETER,defaults={'value':json.dumps(selected),'description':DESCRIPTION})
        return JsonResponse({'ok':True,'scenario':request.database,'enabled':selected})
    except (ValueError,TypeError) as exc:
        return JsonResponse({'error':str(exc)},status=400)

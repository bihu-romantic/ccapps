from django.core.exceptions import PermissionDenied
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from . import operations
from ccAPPSdb.execute.models import Task


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def business_operation(request, operation=None, action=None, task_id=None):
    try:
        if task_id is not None:
            if request.method != "GET":
                return Response({"error": "任务状态只支持查询"}, status=405)
            result = operations.task_status(request, task_id)
        elif operation is None:
            if request.method != "GET":
                return Response({"error": "功能列表只支持查询"}, status=405)
            result = operations.catalog(request)
        elif action == "submit" and request.method == "POST":
            result = operations.submit(request, operation, options=request.data)
        elif action in ("inputs", "results") and request.method == "GET":
            result = (
                operations.read_inputs
                if action == "inputs"
                else operations.read_results
            )(request, operation)
        else:
            return Response({"error": "请求方法或操作无效"}, status=405)
        return Response(result, status=202 if action == "submit" else 200)
    except PermissionDenied:
        return Response({"error": "没有访问此功能的权限"}, status=403)
    except ValueError as exc:
        return Response({"error": str(exc)}, status=400)
    except Task.DoesNotExist:
        return Response({"error": "任务不存在"}, status=404)

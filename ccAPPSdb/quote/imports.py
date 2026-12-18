"""Import inquiry records only; no planning or quotation calculation."""

import csv
import io
import zipfile
from datetime import date, datetime
from pathlib import Path

from django.db import transaction
from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .ctp import DeliveryQuoteForm, perform

COLUMNS = {
    "名称": "name",
    "物料": "item",
    "客户": "customer",
    "地点": "location",
    "数量": "quantity",
    "需求日期": "due",
    "描述": "description",
    "分类": "category",
    "子分类": "subcategory",
    "负责人": "owner",
    "优先级": "priority",
    "交付操作": "operation",
    "最小交付量": "minshipment",
    "最大延迟（天）": "maxlateness_days",
}
REQUIRED = {"item", "customer", "location", "quantity", "due"}
LIMIT = 200


def read_file(upload):
    if upload.size > 2 * 1024 * 1024:
        raise ValueError("文件不能超过2MB")
    content = upload.read()
    suffix = Path(upload.name).suffix.lower()
    if suffix == ".csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = content.decode("gb18030")
            except UnicodeDecodeError:
                raise ValueError("CSV编码无效，请使用UTF-8编码")
        rows = csv.reader(io.StringIO(text))
    elif suffix == ".xlsx":
        from openpyxl import load_workbook

        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if (
                len(archive.infolist()) > 1000
                or sum(x.file_size for x in archive.infolist()) > 20 * 1024 * 1024
            ):
                raise ValueError("Excel文件解压后过大")
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)

        def cells():
            try:
                for row in workbook.active.iter_rows():
                    if any(cell.data_type == "f" for cell in row):
                        raise ValueError("请将Excel公式转换为值后再导入")
                    yield [cell.value for cell in row]
            finally:
                workbook.close()

        rows = cells()
    else:
        raise ValueError("请选择CSV或XLSX文件")
    header = next(rows, None)
    if not header:
        raise ValueError("文件为空")
    fields = []
    for cell in header:
        key = str(cell or "").strip()
        field = COLUMNS.get(key, key if key in COLUMNS.values() else None)
        if not field:
            raise ValueError("不支持的列：" + key + "；请按导入模板整理")
        if field in fields:
            raise ValueError("文件中存在重复列：" + key)
        fields.append(field)
    if not REQUIRED.issubset(fields):
        raise ValueError("缺少物料、客户、地点、数量或需求日期列")
    records = []
    for number, row in enumerate(rows, 2):
        if not any(cell is not None and str(cell).strip() for cell in row):
            continue
        if len(records) >= LIMIT:
            raise ValueError("每次最多导入200条询价")
        if len(row) > len(fields) and any(
            str(cell or "").strip() for cell in row[len(fields) :]
        ):
            raise ValueError("第%d行列数超过表头" % number)
        data = {}
        for key, value in zip(fields, row):
            data[key] = (
                value.isoformat()
                if isinstance(value, (date, datetime))
                else str(value if value is not None else "").strip()
            )
        records.append(data)
    if not records:
        raise ValueError("文件中没有询价记录")
    return records


def validate_rows(database, records):
    if not isinstance(records, list) or not 1 <= len(records) <= LIMIT:
        raise ValueError("请选择1至200条询价数据")
    errors = []
    for index, row in enumerate(records, 2):
        if not isinstance(row, dict) or set(row) - set(COLUMNS.values()):
            errors.append({"row": index, "error": "存在不支持的字段，导入只创建新询价"})
            continue
        form = DeliveryQuoteForm(row)
        if not form.is_valid() or not form.validate_relations(database):
            labels = {value: key for key, value in COLUMNS.items()}
            text = "；".join(
                labels.get(field, field)
                + "："
                + "、".join(str(error) for error in messages)
                for field, messages in form.errors.items()
            )
            errors.append({"row": index, "error": text})
    return errors


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def import_api(request):
    if not request.user.has_perm("input.view_demand"):
        return Response({"error": "没有查看订单的权限"}, status=403)
    if request.method == "GET":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(COLUMNS.keys())
        writer.writerow(
            [
                "询价示例",
                "请填写已有物料",
                "请填写已有客户",
                "请填写已有地点",
                "10",
                "2027-01-15 17:00:00",
                "",
                "",
                "",
                "",
                "1000",
                "",
                "",
                "7",
            ]
        )
        response = HttpResponse(
            "\ufeff" + output.getvalue(), content_type="text/csv; charset=utf-8"
        )
        response["Content-Disposition"] = 'attachment; filename="inquiry-template.csv"'
        return response
    if not request.user.has_perm("input.add_demand"):
        return Response({"error": "没有新增询价的权限"}, status=403)
    try:
        upload = request.FILES.get("file")
        if upload:
            records = read_file(upload)
            errors = validate_rows(request.database, records)
            return Response(
                {
                    "records": records,
                    "errors": errors,
                    "count": len(records),
                    "preview": True,
                }
            )
        if not isinstance(request.data, dict) or request.data.get("action") != "import":
            raise ValueError("请选择文件预览，或提交已核对的导入数据")
        records = request.data.get("records")
        with transaction.atomic(using=request.database):
            errors = validate_rows(request.database, records)
            if errors:
                return Response(
                    {"error": "数据校验未通过，未写入任何询价", "errors": errors},
                    status=400,
                )
            saved = [
                perform(
                    request.database, "save", row, actor=request.user.get_username()
                )
                for row in records
            ]
        return Response(
            {
                "records": saved,
                "count": len(saved),
                "message": "已导入%d条新询价，未执行询期或报价。" % len(saved),
            }
        )
    except (ValueError, OSError, zipfile.BadZipFile, csv.Error) as exc:
        return Response({"error": str(exc)}, status=400)

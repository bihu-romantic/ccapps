"""Convert archived resource schedules into traceable daily workshop workbooks."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def parse_time(value):
    # Archived reports explicitly use China standard time.
    return datetime.fromisoformat(value).replace(tzinfo=None)


def shift_at_finish(value):
    # A batch ending exactly at 08:00/20:00 belongs to the shift just ended.
    before = value - timedelta(microseconds=1)
    day = (before - timedelta(hours=8)).date()
    return day, '白班' if 8 <= before.hour < 20 else '夜班'


def stage_of(resource, definitions):
    definition = definitions.get(resource, {})
    for text in (resource, definition.get('description', ''), definition.get('available', '')):
        match = re.search(r'([1-5])工段', text or '')
        if match:
            return match.group(1) + '工段'
    return None


def style_table(sheet, dates=()):
    sheet.freeze_panes = 'D2'
    sheet.auto_filter.ref = sheet.dimensions
    sheet.row_dimensions[1].height = 36
    for row in sheet:
        for cell in row:
            cell.font = Font(name='微软雅黑', size=10, bold=cell.row == 1,
                             color='FFFFFF' if cell.row == 1 else '243746')
            cell.alignment = Alignment(vertical='center', wrap_text=True)
            if cell.row == 1:
                cell.fill = PatternFill('solid', fgColor='23465C')
            elif cell.row % 2 == 0:
                cell.fill = PatternFill('solid', fgColor='F3F7FA')
            if isinstance(cell.value, datetime):
                cell.number_format = 'yyyy-mm-dd hh:mm:ss'
            elif isinstance(cell.value, (float, int)):
                cell.number_format = '#,##0' if abs(cell.value-round(cell.value)) < 1e-8 else '#,##0.00'
    for col in range(1, sheet.max_column + 1):
        sheet.column_dimensions[get_column_letter(col)].width = 22
    sheet.sheet_view.zoomScale = 85
    sheet.print_title_rows = '1:1'
    sheet.page_setup.orientation = 'landscape'
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True


def export(source_dir, master_path, destination, start=None, days=3):
    master_doc = json.loads(master_path.read_text())
    master = master_doc['data']
    resources = {r['name']: r for r in master['resources']}
    items = {r['name']: r for r in master['items']}
    definitions = defaultdict(list)
    for flow in master['operationMaterials']:
        if float(flow['quantity']) > 0:
            definitions[flow['operation']].append(flow)

    book = openpyxl.Workbook()
    readme = book.active
    readme.title = '使用说明'
    instructions = [
        '场景7 · 工段日作业计划（修订版）',
        '数据来源为归档FAS、CP明细；本文件未重算算法，也不是此前CP复跑结果。',
        '统一三日窗口；工段页展示窗口内有占用的任务，全部任务仍保留在工单主表，跨窗任务另列。',
        '白班08:00—20:00；夜班20:00—次日08:00。恰好结束于班次边界的完工量归上一班。',
        '班次列为整单计划完工批量，不是班次生产任务分摊；在制占用另列白夜班时段，绝不按自然时长硬拆产量。',
        '排程时段含休班/暂停跨度，不作为有效工时；归档未含完整停机与执行日历，因此不计算班产能/JPH/有效人时。',
        '同一工单可出现在多个工段页。每页只列本工段设备和人员；完工批量为重复展示，不得跨工段直接求和。',
        '工单总数在方案核对中按参考号去重；产出数量仅在产出明细按物料列出，不混加不同物料或工序的数量。',
        '产出明细数量=归档工单批量×归档工艺正向系数，是推算计划产出；没有实际物料流水快照，不宣称实际入库或完全同版。',
        '主物料和联产物料全部列出。同一联产工单的设备/人员占用仅在资源明细按归档记录保留，不乘产出物料数。',
        '多设备记录保持原样，不擅自判定为可替代机台；多设备/跨工段任务列入待核对事项。',
        '工单参考号不是ERP任务单号；归档资源明细没有订单归属关系，原订单对照表单独保留，不凭物料猜配订单。',
        '客户身份、库存、SNP、经济批量、换模、实绩和投料等无同版来源的字段不补造。',
        '非整数批量保留源精度并标记待确认单位/取整规则，不能直接把显示格式变成整件数量。',
        '来源只涵盖建议状态且带设备/人员/模具记录的制造工单；无资源工序、其他状态及完整工单树仍需补全源快照。',
        '历史CP结果不等于近期CP已通过物料可行性验证；当前修订只修复导出表达与统计。',
    ]
    for text in instructions:
        readme.append([text])
    readme.column_dimensions['A'].width = 120
    for row in readme:
        row[0].alignment = Alignment(wrap_text=True, vertical='center')
        readme.row_dimensions[row[0].row].height = 38
    readme['A1'].font = Font(name='微软雅黑', size=17, bold=True)

    headers = {
        '方案核对': ['方案', '源工单数（去重）', '主表工单数', '工段占用行数（非工单数）', '窗口内完工工单数', '跨窗工单数', '多产出工单数', '产出明细行数', '统计窗口', '范围'],
        '工单主表': ['方案', '工单参考号', '工序', '主物料编码', '主物料名称', '工单批量', '计划开始', '计划结束', '参与工段', '设备', '人员占用（分工段）', '模具', '完工生产日', '完工班次', '窗口归属', '核对状态'],
        '产出明细': ['方案', '工单参考号', '工序', '产出物料编码', '产出物料名称', '单位待确认', '正向工艺系数', '工单批量', '推算计划产出数量', '计划完工', '完工生产日', '完工班次', '窗口内完工', '数量来源'],
        '资源占用明细': ['方案', '工单参考号', '资源类型', '资源', '资源工段', '占用数量', '开始', '结束', '工序', '核对状态'],
        '跨窗工单': ['方案', '工单参考号', '物料编码', '物料名称', '工单批量', '开始', '结束', '参与工段', '跨窗类型'],
        '原订单对照': ['方案', '原订单号', '需求类别', '物料编码', '物料名称', '需求数量', '已计划数量', '需求日期', '计划交付日期', '归档结果', '说明'],
        '待核对事项': ['方案', '工单参考号', '问题', '说明', '状态'],
        '来源记录': ['来源', '文件', 'SHA256', '用途'],
    }
    sheets = {}
    for name, values in headers.items():
        sheets[name] = book.create_sheet(name)
        sheets[name].append(values)
    sheets['来源记录'].append(['归档工艺', str(master_path), hashlib.sha256(master_path.read_bytes()).hexdigest(), '物料名称、资源工段和产出系数；不代替实际物料流水'])
    review_counts = defaultdict(int)
    expected = {}
    for scheme in ('FAS', 'CP'):
        path = source_dir / (scheme + '_订单设备人员模具排产结果.html')
        data = json.JSONDecoder().raw_decode(path.read_text().split('const DATA=', 1)[1])[0]
        origin = parse_time(start or data['origin'])
        assert origin.hour == 8 and origin.minute == 0, '窗口必须从08:00开始'
        limit = origin + timedelta(days=days)
        dates = [(origin + timedelta(days=i)).date() for i in range(days)]
        sheets['来源记录'].append([scheme, str(path), hashlib.sha256(path.read_bytes()).hexdigest(), '工单起止、批量、资源记录、订单对照'])
        groups = defaultdict(list)
        for assignment in data['assignments']:
            groups[assignment['reference']].append(assignment)
        per_stage = defaultdict(list)
        counter = defaultdict(int)

        def issue(ref, kind, text):
            sheets['待核对事项'].append([scheme, ref, kind, text, '待核对'])
            review_counts[kind] += 1

        for ref, rows in groups.items():
            row = rows[0]
            assert all((r['operation'], r['item'], r['quantity'], r['start'], r['finish']) == (row['operation'], row['item'], row['quantity'], row['start'], row['finish']) for r in rows), ref
            begin, end = parse_time(row['start']), parse_time(row['finish'])
            assert end >= begin
            qty = Decimal(str(row['quantity']))
            resource_rows = {}
            for r in rows:
                key = (r['category'], r['resource'])
                # Do not silently discard conflicting resource records.
                assert key not in resource_rows or resource_rows[key]['resource_qty'] == r['resource_qty'], (ref, key)
                resource_rows[key] = r
            local = defaultdict(list)
            for r in resource_rows.values():
                stage = stage_of(r['resource'], resources)
                if stage or r['category'] != '模具':
                    local[stage or '归属待确认'].append(r)
                stage = stage or ('工单共用' if r['category'] == '模具' else '归属待确认')
                sheets['资源占用明细'].append([scheme, ref, r['category'], r['resource'], stage, r['resource_qty'], begin, end, row['operation'], '来源记录，未推测可替代关系'])
            if not local:
                local['归属待确认'] = list(resource_rows.values())
            stages = sorted(local)
            equipment = sorted(r['resource'] for r in resource_rows.values() if r['category'] == '设备')
            personnel = [f"{r['resource']}：{r['resource_qty']:g}" for r in resource_rows.values() if r['category'] == '人员']
            molds = sorted(r['resource'] for r in resource_rows.values() if r['category'] == '模具')
            done_day, shift = shift_at_finish(end)
            in_window = origin < end <= limit
            overlap = begin < limit and end > origin
            if len(stages) > 1:
                issue(ref, '跨工段协同', '、'.join(stages) + '；已在各工段页分别显示本地占用，工单只在主表统计一次。')
            if len(equipment) > 1:
                issue(ref, '多设备关系', '、'.join(equipment) + '；按归档负荷保留，需确认同时占用或可选路径。')
            if qty != qty.to_integral_value():
                issue(ref, '非整数工单批量', str(qty) + '；未提供同版计量单位，不自动取整。')
            output_flows = definitions.get(row['operation'], [])
            if not output_flows:
                issue(ref, '缺少产出定义', row['operation'] + '；不以主物料数量代替完整物料流水。')
            if len({f['item'] for f in output_flows}) > 1:
                counter['coproduct'] += 1
            # One material row per item/location; combine duplicate positive flows.
            production = defaultdict(Decimal)
            for flow in output_flows:
                production[flow['item']] += Decimal(str(flow['quantity']))
            for item, coefficient in production.items():
                sheets['产出明细'].append([scheme, ref, row['operation'], item, items.get(item, {}).get('description', item), '待确认', float(coefficient), float(qty), float(qty * coefficient), end, str(done_day), shift, '是' if in_window else '否', '按归档工艺推算，待实际物料流水核验'])
                counter['outputs'] += 1
            if begin < origin or end > limit:
                counter['outside'] += 1
                why = '窗口后任务' if begin >= limit else '跨窗口边界'
                sheets['跨窗工单'].append([scheme, ref, row['item'], row['item_name'], float(qty), begin, end, '、'.join(stages), why])
            counter['inside'] += int(in_window)
            state = '跨工段/多设备待核对' if len(stages) > 1 or len(equipment) > 1 else '来源范围内已对照'
            sheets['工单主表'].append([scheme, ref, row['operation'], row['item'], row['item_name'], float(qty), begin, end, '、'.join(stages), '、'.join(equipment), '；'.join(personnel), '、'.join(molds), str(done_day), shift, '窗口内完工' if in_window else '窗口外完工', state])
            if overlap:
                for stage, occupied in local.items():
                    per_stage[stage].append(dict(ref=ref, row=row, qty=float(qty), start=begin, end=end, resources=occupied, done_day=done_day, shift=shift, in_window=in_window, outputs='；'.join(f"{item}×{coefficient}" for item, coefficient in production.items()), state=state))
            else:
                issue(ref, '窗口外排程', f'{begin} 至 {end}，已保留在主表和跨窗工单，不挤入三日作业表。')
        for order in data['orders']:
            sheets['原订单对照'].append([scheme, order['order_no'], order['category'], order['item'], order['item_name'], order['quantity'], order['planned'], parse_time(order['due']) if order['due'] else None, parse_time(order['deliverydate']) if order['deliverydate'] else None, order['result'], '无订单到工单的归属快照，未猜配；零需求不纳入完成率'])
        stage_count = 0
        for stage, tasks in sorted(per_stage.items()):
            sheet = book.create_sheet(scheme + '_' + stage)
            tail = 9 + days * 4
            last = tail + 3
            sheet.merge_cells(start_row=1, start_column=1, end_row=2, end_column=last)
            sheet.cell(1, 1, f'{scheme} · {stage}日作业安排\n{origin:%Y-%m-%d %H:%M}—{limit:%Y-%m-%d %H:%M}')
            sheet.cell(1, 1).font = Font(name='微软雅黑', size=16, bold=True)
            sheet.cell(1, 1).alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            sheet.row_dimensions[1].height = 30
            sheet.row_dimensions[2].height = 24
            sheet.merge_cells(start_row=3, start_column=1, end_row=3, end_column=last)
            sheet.cell(3, 1, '完工批量≠班次生产任务量；跨工段重复展示，不得跨页累加。时段为排程跨度，非有效工时。产出物料参见产出明细。')
            sheet.cell(3, 1).alignment = Alignment(wrap_text=True)
            sheet.row_dimensions[3].height = 30
            fixed = ['生产工段', '本工段设备', '工单参考号', '主物料编码', '主物料名称', '本工段人数', '工单批量（重复展示）', '产出物料×系数']
            for col, title in enumerate(fixed, 1):
                sheet.merge_cells(start_row=5, start_column=col, end_row=6, end_column=col)
                sheet.cell(5, col, title)
            for i, date in enumerate(dates):
                col = 9 + i * 4
                sheet.merge_cells(start_row=5, start_column=col, end_row=5, end_column=col + 3)
                sheet.cell(5, col, str(date))
                for j, text in enumerate(['白班占用时段', '夜班占用时段', '白班计划完工批量', '夜班计划完工批量']):
                    sheet.cell(6, col + j, text)
            for j, text in enumerate(['完整计划开始', '完整计划结束', '本工单模具', '核对状态']):
                sheet.merge_cells(start_row=5, start_column=tail+j, end_row=6, end_column=tail+j)
                sheet.cell(5, tail+j, text)
            for index, task in enumerate(sorted(tasks, key=lambda t: ('、'.join(sorted(r['resource'] for r in t['resources'] if r['category'] == '设备')), t['start'], t['ref'])), 7):
                occupied = task['resources']
                local_machines = '、'.join(sorted(r['resource'] for r in occupied if r['category'] == '设备'))
                people = sum(float(r['resource_qty']) for r in occupied if r['category'] == '人员')
                values = [stage, local_machines, task['ref'], task['row']['item'], task['row']['item_name'], people if any(r['category'] == '人员' for r in occupied) else None, task['qty'], task['outputs']]
                for col, value in enumerate(values, 1):
                    sheet.cell(index, col, value)
                for i, date in enumerate(dates):
                    day_start = datetime.combine(date, datetime.min.time()) + timedelta(hours=8)
                    for j, shift_start in enumerate([day_start, day_start + timedelta(hours=12)]):
                        a, b = max(shift_start, task['start']), min(shift_start + timedelta(hours=12), task['end'])
                        if a < b:
                            sheet.cell(index, 9+i*4+j, a.strftime('%H:%M') + '—' + ('次日' if b.date() > date else '') + b.strftime('%H:%M'))
                    if task['in_window'] and task['done_day'] == date:
                        sheet.cell(index, 9+i*4+(2 if task['shift'] == '白班' else 3), task['qty'])
                for j, value in enumerate([task['start'], task['end'], '、'.join(sorted({r['resource'] for r in groups[task['ref']] if r['category'] == '模具'})), task['state']]):
                    sheet.cell(index, tail+j, value)
                stage_count += 1
            border = Side(style='thin', color='C5D0D9')
            for row in sheet.iter_rows(min_row=5):
                for cell in row:
                    cell.font = Font(name='微软雅黑', size=9, bold=cell.row <= 6)
                    cell.alignment = Alignment(vertical='center', wrap_text=True, horizontal='center')
                    cell.border = Border(left=border, right=border, top=border, bottom=border)
                    if cell.row <= 6:
                        cell.fill = PatternFill('solid', fgColor='DCEAF4' if cell.column < 9 else 'FFF0D9')
                    elif cell.row % 2 == 0:
                        cell.fill = PatternFill('solid', fgColor='F5F8FA')
                    if isinstance(cell.value, datetime):
                        cell.number_format = 'mm-dd hh:mm'
                    elif isinstance(cell.value, (float, int)):
                        cell.number_format = '#,##0' if abs(cell.value-round(cell.value)) < 1e-8 else '#,##0.00'
            for col in range(1, last + 1):
                sheet.column_dimensions[get_column_letter(col)].width = 13
            for col, width in [(2, 20), (3, 12), (4, 19), (5, 27), (8, 32), (tail, 18), (tail+1, 18), (tail+2, 23), (tail+3, 20)]:
                sheet.column_dimensions[get_column_letter(col)].width = width
            for index in range(5, sheet.max_row + 1):
                sheet.row_dimensions[index].height = 36 if index <= 6 else 44
            sheet.freeze_panes = 'I7'
            sheet.auto_filter.ref = f'A6:{get_column_letter(last)}{sheet.max_row}'
            sheet.print_title_rows = '1:6'
            sheet.print_title_cols = 'A:H'
            sheet.print_area = sheet.dimensions
            sheet.page_setup.orientation = 'landscape'
            sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
            # Let width paginate instead of shrinking all columns to one tiny page.
            sheet.page_setup.scale = 80
            sheet.sheet_properties.pageSetUpPr.fitToPage = False
            sheet.sheet_view.zoomScale = 80
        sheets['方案核对'].append([scheme, len(groups), len(groups), stage_count, counter['inside'], counter['outside'], counter['coproduct'], counter['outputs'], f'{origin} 至 {limit}', '仅归档资源工单；不同工段行数不相加为产量'])
        expected[scheme] = dict(refs=len(groups), stages=stage_count, outputs=counter['outputs'], resources=sum(len({(r['category'],r['resource']) for r in rows}) for rows in groups.values()))
    for sheet in sheets.values():
        style_table(sheet)
    for sheet in [sheets['工单主表'], sheets['产出明细'], sheets['原订单对照']]:
        sheet.column_dimensions['C'].width = 45
        sheet.column_dimensions['E'].width = 32
    destination.parent.mkdir(parents=True, exist_ok=True)
    book.save(destination)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, required=True)
    parser.add_argument('--master', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start')
    parser.add_argument('--days', type=int, default=3, choices=range(1, 8))
    args = parser.parse_args()
    print(json.dumps(export(args.source_dir, args.master, args.output, args.start, args.days), ensure_ascii=False))


if __name__ == '__main__':
    main()

from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, make_response, send_file
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from io import BytesIO
from functools import wraps
import json

from models import db, Supply, SupplyCategory, Usage, Transfer, Repair, Scapping, Requisition, RequisitionItem
from models import Budget, MonthlyBudget, Department, User, OperationLog, Message
from models import SUPPLY_TYPES, OPERATION_TYPES
from app import module_permission_required, log_operation

bp = Blueprint('report', __name__, url_prefix='/report')

def get_month_range(year, month):
    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = date(year, month + 1, 1) - timedelta(days=1)
    return start_date, end_date

def get_quarter_range(year, quarter):
    quarters = {
        1: (1, 3),
        2: (4, 6),
        3: (7, 9),
        4: (10, 12)
    }
    start_month, end_month = quarters.get(quarter, (1, 12))
    start_date = date(year, start_month, 1)
    if end_month == 12:
        end_date = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        end_date = date(year, end_month + 1, 1) - timedelta(days=1)
    return start_date, end_date

def export_to_excel(data, headers, sheet_name='Sheet1'):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
        from openpyxl.utils import get_column_letter
        
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name
        
        header_font = Font(bold=True, size=12)
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font_white = Font(bold=True, size=12, color="FFFFFF")
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border
        
        for row_idx, row_data in enumerate(data, 2):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.border = thin_border
                cell.alignment = Alignment(horizontal='left')
        
        for col_idx in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = 18
        
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output
    except ImportError:
        return None

def export_to_word(data, headers, title='报表'):
    try:
        from docx import Document
        from docx.shared import Inches, Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        
        doc = Document()
        
        title_para = doc.add_heading(title, level=0)
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        date_para = doc.add_paragraph()
        date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        date_para.add_run(f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
        
        doc.add_paragraph()
        
        if headers and data:
            table = doc.add_table(rows=len(data) + 1, cols=len(headers))
            table.style = 'Table Grid'
            
            for col_idx, header in enumerate(headers):
                cell = table.rows[0].cells[col_idx]
                cell.text = header
                for para in cell.paragraphs:
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in para.runs:
                        run.bold = True
            
            for row_idx, row_data in enumerate(data, 1):
                for col_idx, value in enumerate(row_data):
                    cell = table.rows[row_idx].cells[col_idx]
                    cell.text = str(value) if value is not None else ''
        
        output = BytesIO()
        doc.save(output)
        output.seek(0)
        return output
    except ImportError:
        return None

@bp.route('/')
@login_required
@module_permission_required('report', 'view')
def index():
    today = date.today()
    current_year = today.year
    current_month = today.month
    
    context = {
        'current_year': current_year,
        'current_month': current_month,
        'supply_types': SUPPLY_TYPES,
    }
    
    return render_template('report/index.html', **context)

@bp.route('/consumable')
@login_required
@module_permission_required('report', 'view')
def consumable():
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    category_id = request.args.get('category_id', None, type=int)
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    query = Usage.query.join(Supply, Usage.supply_id == Supply.id)
    query = query.join(SupplyCategory, Supply.category_id == SupplyCategory.id)
    query = query.filter(Usage.created_at >= start_date)
    query = query.filter(Usage.created_at <= end_date + timedelta(days=1))
    
    if category_id:
        query = query.filter(SupplyCategory.id == category_id)
    
    consumable_type = 'consumable'
    query = query.filter(SupplyCategory.type == consumable_type)
    
    usages = query.all()
    
    supply_stats = {}
    for usage in usages:
        supply = usage.supply
        if supply.id not in supply_stats:
            supply_stats[supply.id] = {
                'supply': supply,
                'quantity': 0,
                'amount': 0,
                'usage_count': 0
            }
        supply_stats[supply.id]['quantity'] += usage.quantity
        supply_stats[supply.id]['amount'] += usage.quantity * (supply.price or 0)
        supply_stats[supply.id]['usage_count'] += 1
    
    stats_list = sorted(supply_stats.values(), key=lambda x: x['quantity'], reverse=True)
    
    total_quantity = sum(s['quantity'] for s in stats_list)
    total_amount = sum(s['amount'] for s in stats_list)
    
    categories = SupplyCategory.query.filter_by(type='consumable', is_active=True).all()
    
    context = {
        'stats_list': stats_list,
        'total_quantity': total_quantity,
        'total_amount': total_amount,
        'year': year,
        'month': month,
        'quarter': quarter,
        'categories': categories,
        'selected_category_id': category_id,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render_template('report/consumable.html', **context)

@bp.route('/consumable/export/<format>')
@login_required
@module_permission_required('report', 'export')
def export_consumable(format):
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    category_id = request.args.get('category_id', None, type=int)
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    query = Usage.query.join(Supply, Usage.supply_id == Supply.id)
    query = query.join(SupplyCategory, Supply.category_id == SupplyCategory.id)
    query = query.filter(Usage.created_at >= start_date)
    query = query.filter(Usage.created_at <= end_date + timedelta(days=1))
    
    if category_id:
        query = query.filter(SupplyCategory.id == category_id)
    
    consumable_type = 'consumable'
    query = query.filter(SupplyCategory.type == consumable_type)
    
    usages = query.all()
    
    supply_stats = {}
    for usage in usages:
        supply = usage.supply
        if supply.id not in supply_stats:
            supply_stats[supply.id] = {
                'supply': supply,
                'quantity': 0,
                'amount': 0,
                'usage_count': 0
            }
        supply_stats[supply.id]['quantity'] += usage.quantity
        supply_stats[supply.id]['amount'] += usage.quantity * (supply.price or 0)
        supply_stats[supply.id]['usage_count'] += 1
    
    stats_list = sorted(supply_stats.values(), key=lambda x: x['quantity'], reverse=True)
    
    headers = ['物资名称', '资产编码', '规格型号', '单位', '领用数量', '领用金额', '领用次数']
    data = []
    
    for stat in stats_list:
        supply = stat['supply']
        data.append([
            supply.name,
            supply.asset_code or '',
            supply.specification or '',
            supply.unit or '',
            stat['quantity'],
            f'¥{stat["amount"]:.2f}',
            stat['usage_count']
        ])
    
    total_quantity = sum(s['quantity'] for s in stats_list)
    total_amount = sum(s['amount'] for s in stats_list)
    data.append(['合计', '', '', '', total_quantity, f'¥{total_amount:.2f}', len(stats_list)])
    
    if format == 'excel':
        output = export_to_excel(data, headers, '耗材消耗报表')
        if output:
            log_operation('export', 'report', f'导出耗材消耗报表(Excel)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'耗材消耗报表_{datetime.now().strftime("%Y%m%d")}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        else:
            flash('导出失败：缺少openpyxl库', 'danger')
            return redirect(url_for('report.consumable'))
    
    elif format == 'word':
        output = export_to_word(data, headers, '耗材消耗报表')
        if output:
            log_operation('export', 'report', f'导出耗材消耗报表(Word)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'耗材消耗报表_{datetime.now().strftime("%Y%m%d")}.docx',
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash('导出失败：缺少python-docx库', 'danger')
            return redirect(url_for('report.consumable'))
    
    return redirect(url_for('report.consumable'))

@bp.route('/budget')
@login_required
@module_permission_required('report', 'view')
def budget():
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    department_id = request.args.get('department_id', None, type=int)
    
    budgets = Budget.query.filter_by(year=year)
    if department_id:
        budgets = budgets.filter_by(department_id=department_id)
    budgets = budgets.all()
    
    monthly_budgets = []
    for budget in budgets:
        mbs = MonthlyBudget.query.filter_by(annual_budget_id=budget.id).order_by(MonthlyBudget.month).all()
        monthly_budgets.extend(mbs)
    
    departments = Department.query.filter_by(is_active=True).all()
    
    context = {
        'budgets': budgets,
        'monthly_budgets': monthly_budgets,
        'year': year,
        'departments': departments,
        'selected_department_id': department_id,
    }
    
    return render_template('report/budget.html', **context)

@bp.route('/budget/export/<format>')
@login_required
@module_permission_required('report', 'export')
def export_budget(format):
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    department_id = request.args.get('department_id', None, type=int)
    
    budgets = Budget.query.filter_by(year=year)
    if department_id:
        budgets = budgets.filter_by(department_id=department_id)
    budgets = budgets.all()
    
    headers = ['部门', '年度', '预算总额', '已使用', '剩余', '结转金额', '使用率(%)']
    data = []
    
    for budget in budgets:
        dept = budget.department
        percentage = (budget.used_amount / budget.total_amount * 100) if budget.total_amount > 0 else 0
        data.append([
            dept.name if dept else '',
            budget.year,
            f'¥{budget.total_amount:.2f}',
            f'¥{budget.used_amount:.2f}',
            f'¥{budget.remaining_amount:.2f}',
            f'¥{budget.carryover_amount:.2f}',
            f'{percentage:.1f}%'
        ])
    
    total_total = sum(b.total_amount for b in budgets)
    total_used = sum(b.used_amount for b in budgets)
    total_remaining = sum(b.remaining_amount for b in budgets)
    total_carryover = sum(b.carryover_amount for b in budgets)
    avg_percentage = (total_used / total_total * 100) if total_total > 0 else 0
    
    data.append(['合计', year, f'¥{total_total:.2f}', f'¥{total_used:.2f}', f'¥{total_remaining:.2f}', f'¥{total_carryover:.2f}', f'{avg_percentage:.1f}%'])
    
    if format == 'excel':
        output = export_to_excel(data, headers, '预算使用报表')
        if output:
            log_operation('export', 'report', f'导出预算使用报表(Excel)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'预算使用报表_{year}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        else:
            flash('导出失败：缺少openpyxl库', 'danger')
            return redirect(url_for('report.budget'))
    
    elif format == 'word':
        output = export_to_word(data, headers, '预算使用报表')
        if output:
            log_operation('export', 'report', f'导出预算使用报表(Word)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'预算使用报表_{year}.docx',
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash('导出失败：缺少python-docx库', 'danger')
            return redirect(url_for('report.budget'))
    
    return redirect(url_for('report.budget'))

@bp.route('/repair-scapping')
@login_required
@module_permission_required('report', 'view')
def repair_scapping():
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    repairs = Repair.query.filter(
        Repair.created_at >= start_date,
        Repair.created_at <= end_date + timedelta(days=1)
    ).all()
    
    scappings = Scapping.query.filter(
        Scapping.scapping_date >= start_date,
        Scapping.scapping_date <= end_date + timedelta(days=1)
    ).all()
    
    repair_stats = {
        'total': len(repairs),
        'total_cost': sum(r.repair_cost or 0 for r in repairs),
        'by_result': {}
    }
    
    for repair in repairs:
        result = repair.repair_result or '未知'
        if result not in repair_stats['by_result']:
            repair_stats['by_result'][result] = {'count': 0, 'cost': 0}
        repair_stats['by_result'][result]['count'] += 1
        repair_stats['by_result'][result]['cost'] += repair.repair_cost or 0
    
    scapping_stats = {
        'total': len(scappings),
        'total_quantity': sum(s.quantity for s in scappings),
        'by_reason': {}
    }
    
    for scapping in scappings:
        reason = scapping.reason or '未知'
        if reason not in scapping_stats['by_reason']:
            scapping_stats['by_reason'][reason] = {'count': 0, 'quantity': 0}
        scapping_stats['by_reason'][reason]['count'] += 1
        scapping_stats['by_reason'][reason]['quantity'] += scapping.quantity
    
    context = {
        'repairs': repairs,
        'scappings': scappings,
        'repair_stats': repair_stats,
        'scapping_stats': scapping_stats,
        'year': year,
        'month': month,
        'quarter': quarter,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render_template('report/repair_scapping.html', **context)

@bp.route('/repair-scapping/export/<format>')
@login_required
@module_permission_required('report', 'export')
def export_repair_scapping(format):
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    repairs = Repair.query.filter(
        Repair.created_at >= start_date,
        Repair.created_at <= end_date + timedelta(days=1)
    ).all()
    
    scappings = Scapping.query.filter(
        Scapping.scapping_date >= start_date,
        Scapping.scapping_date <= end_date + timedelta(days=1)
    ).all()
    
    headers = ['类型', '物资名称', '资产编码', '日期', '问题描述/原因', '维修费用/数量', '结果/状态']
    data = []
    
    for repair in repairs:
        supply = repair.supply
        data.append([
            '维修',
            supply.name if supply else '',
            supply.asset_code if supply else '',
            repair.repair_date.strftime('%Y-%m-%d') if repair.repair_date else '',
            repair.problem_description or '',
            f'¥{repair.repair_cost:.2f}' if repair.repair_cost else '¥0.00',
            repair.repair_result or ''
        ])
    
    for scapping in scappings:
        supply = scapping.supply
        data.append([
            '报废',
            supply.name if supply else '',
            supply.asset_code if supply else '',
            scapping.scapping_date.strftime('%Y-%m-%d') if scapping.scapping_date else '',
            scapping.reason or '',
            f'{scapping.quantity} 件',
            scapping.status or ''
        ])
    
    total_repair_cost = sum(r.repair_cost or 0 for r in repairs)
    total_scapping_qty = sum(s.quantity for s in scappings)
    data.append(['合计', '', '', '', f'维修{len(repairs)}次，报废{len(scappings)}次', f'维修费用:¥{total_repair_cost:.2f}, 报废数量:{total_scapping_qty}件', ''])
    
    if format == 'excel':
        output = export_to_excel(data, headers, '维修报废统计')
        if output:
            log_operation('export', 'report', f'导出维修报废统计报表(Excel)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'维修报废统计_{datetime.now().strftime("%Y%m%d")}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        else:
            flash('导出失败：缺少openpyxl库', 'danger')
            return redirect(url_for('report.repair_scapping'))
    
    elif format == 'word':
        output = export_to_word(data, headers, '维修报废统计报表')
        if output:
            log_operation('export', 'report', f'导出维修报废统计报表(Word)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'维修报废统计_{datetime.now().strftime("%Y%m%d")}.docx',
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash('导出失败：缺少python-docx库', 'danger')
            return redirect(url_for('report.repair_scapping'))
    
    return redirect(url_for('report.repair_scapping'))

@bp.route('/usage-ranking')
@login_required
@module_permission_required('report', 'view')
def usage_ranking():
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    by_type = request.args.get('by', 'department')
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    query = Usage.query.filter(
        Usage.created_at >= start_date,
        Usage.created_at <= end_date + timedelta(days=1)
    )
    
    usages = query.all()
    
    if by_type == 'department':
        ranking = {}
        for usage in usages:
            dept = usage.department
            dept_id = dept.id if dept else 0
            if dept_id not in ranking:
                ranking[dept_id] = {
                    'dept': dept,
                    'quantity': 0,
                    'amount': 0,
                    'usage_count': 0
                }
            supply = usage.supply
            ranking[dept_id]['quantity'] += usage.quantity
            ranking[dept_id]['amount'] += usage.quantity * (supply.price or 0 if supply else 0)
            ranking[dept_id]['usage_count'] += 1
        
        ranking_list = sorted(ranking.values(), key=lambda x: x['amount'], reverse=True)
        
    elif by_type == 'user':
        ranking = {}
        for usage in usages:
            user = usage.user
            user_id = user.id if user else 0
            if user_id not in ranking:
                ranking[user_id] = {
                    'user': user,
                    'quantity': 0,
                    'amount': 0,
                    'usage_count': 0
                }
            supply = usage.supply
            ranking[user_id]['quantity'] += usage.quantity
            ranking[user_id]['amount'] += usage.quantity * (supply.price or 0 if supply else 0)
            ranking[user_id]['usage_count'] += 1
        
        ranking_list = sorted(ranking.values(), key=lambda x: x['amount'], reverse=True)
        
    else:
        ranking_list = []
    
    total_amount = sum(r['amount'] for r in ranking_list)
    total_quantity = sum(r['quantity'] for r in ranking_list)
    
    context = {
        'ranking_list': ranking_list,
        'by_type': by_type,
        'total_amount': total_amount,
        'total_quantity': total_quantity,
        'year': year,
        'month': month,
        'quarter': quarter,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render_template('report/usage_ranking.html', **context)

@bp.route('/usage-ranking/export/<format>')
@login_required
@module_permission_required('report', 'export')
def export_usage_ranking(format):
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', None, type=int)
    quarter = request.args.get('quarter', None, type=int)
    by_type = request.args.get('by', 'department')
    
    start_date = None
    end_date = None
    
    if month:
        start_date, end_date = get_month_range(year, month)
    elif quarter:
        start_date, end_date = get_quarter_range(year, quarter)
    else:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    
    query = Usage.query.filter(
        Usage.created_at >= start_date,
        Usage.created_at <= end_date + timedelta(days=1)
    )
    
    usages = query.all()
    
    if by_type == 'department':
        ranking = {}
        for usage in usages:
            dept = usage.department
            dept_id = dept.id if dept else 0
            if dept_id not in ranking:
                ranking[dept_id] = {
                    'dept': dept,
                    'quantity': 0,
                    'amount': 0,
                    'usage_count': 0
                }
            supply = usage.supply
            ranking[dept_id]['quantity'] += usage.quantity
            ranking[dept_id]['amount'] += usage.quantity * (supply.price or 0 if supply else 0)
            ranking[dept_id]['usage_count'] += 1
        
        ranking_list = sorted(ranking.values(), key=lambda x: x['amount'], reverse=True)
        
        headers = ['排名', '部门名称', '领用数量', '领用金额', '领用次数', '占比(%)']
        data = []
        
        total_amount = sum(r['amount'] for r in ranking_list)
        
        for idx, r in enumerate(ranking_list, 1):
            dept = r['dept']
            percentage = (r['amount'] / total_amount * 100) if total_amount > 0 else 0
            data.append([
                idx,
                dept.name if dept else '未知',
                r['quantity'],
                f'¥{r["amount"]:.2f}',
                r['usage_count'],
                f'{percentage:.1f}%'
            ])
        
    else:
        ranking = {}
        for usage in usages:
            user = usage.user
            user_id = user.id if user else 0
            if user_id not in ranking:
                ranking[user_id] = {
                    'user': user,
                    'quantity': 0,
                    'amount': 0,
                    'usage_count': 0
                }
            supply = usage.supply
            ranking[user_id]['quantity'] += usage.quantity
            ranking[user_id]['amount'] += usage.quantity * (supply.price or 0 if supply else 0)
            ranking[user_id]['usage_count'] += 1
        
        ranking_list = sorted(ranking.values(), key=lambda x: x['amount'], reverse=True)
        
        headers = ['排名', '员工姓名', '所属部门', '领用数量', '领用金额', '领用次数']
        data = []
        
        for idx, r in enumerate(ranking_list, 1):
            user = r['user']
            data.append([
                idx,
                user.real_name if user else '未知',
                user.department.name if user and user.department else '',
                r['quantity'],
                f'¥{r["amount"]:.2f}',
                r['usage_count']
            ])
    
    if format == 'excel':
        title = '部门领用排行' if by_type == 'department' else '员工领用排行'
        output = export_to_excel(data, headers, title)
        if output:
            log_operation('export', 'report', f'导出{title}(Excel)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'{title}_{datetime.now().strftime("%Y%m%d")}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        else:
            flash('导出失败：缺少openpyxl库', 'danger')
            return redirect(url_for('report.usage_ranking'))
    
    elif format == 'word':
        title = '部门领用排行' if by_type == 'department' else '员工领用排行'
        output = export_to_word(data, headers, title)
        if output:
            log_operation('export', 'report', f'导出{title}(Word)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'{title}_{datetime.now().strftime("%Y%m%d")}.docx',
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash('导出失败：缺少python-docx库', 'danger')
            return redirect(url_for('report.usage_ranking'))
    
    return redirect(url_for('report.usage_ranking'))

from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from io import BytesIO
from functools import wraps

from models import db, OperationLog, User, Department
from models import OPERATION_TYPES
from app import module_permission_required, log_operation
from routes.report import export_to_excel, export_to_word

bp = Blueprint('log', __name__, url_prefix='/log')

@bp.route('/')
@login_required
@module_permission_required('log', 'view')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    operator_id = request.args.get('operator_id', None, type=int)
    operation_type = request.args.get('operation_type', None)
    operation_module = request.args.get('operation_module', None)
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)
    
    query = OperationLog.query
    
    if operator_id:
        query = query.filter_by(operator_id=operator_id)
    if operation_type:
        query = query.filter_by(operation_type=operation_type)
    if operation_module:
        query = query.filter_by(operation_module=operation_module)
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(OperationLog.created_at >= start_dt)
        except:
            pass
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(OperationLog.created_at < end_dt)
        except:
            pass
    
    pagination = query.order_by(OperationLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    operators = User.query.filter_by(is_active=True).all()
    
    modules = db.session.query(OperationLog.operation_module).distinct().all()
    module_list = [m[0] for m in modules if m[0]]
    
    context = {
        'pagination': pagination,
        'logs': pagination.items,
        'operators': operators,
        'operation_types': OPERATION_TYPES,
        'modules': module_list,
        'operator_id': operator_id,
        'operation_type': operation_type,
        'operation_module': operation_module,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render_template('log/index.html', **context)

@bp.route('/<int:log_id>')
@login_required
@module_permission_required('log', 'view')
def detail(log_id):
    log = OperationLog.query.get_or_404(log_id)
    
    context = {
        'log': log,
        'operation_types': OPERATION_TYPES,
    }
    
    return render_template('log/detail.html', **context)

@bp.route('/export/<format>')
@login_required
@module_permission_required('log', 'view')
def export(format):
    operator_id = request.args.get('operator_id', None, type=int)
    operation_type = request.args.get('operation_type', None)
    operation_module = request.args.get('operation_module', None)
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)
    
    query = OperationLog.query
    
    if operator_id:
        query = query.filter_by(operator_id=operator_id)
    if operation_type:
        query = query.filter_by(operation_type=operation_type)
    if operation_module:
        query = query.filter_by(operation_module=operation_module)
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(OperationLog.created_at >= start_dt)
        except:
            pass
    
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
            query = query.filter(OperationLog.created_at < end_dt)
        except:
            pass
    
    logs = query.order_by(OperationLog.created_at.desc()).all()
    
    headers = ['操作时间', '操作人员', '操作类型', '操作模块', '操作描述', 'IP地址']
    data = []
    
    for log in logs:
        operator = log.operator
        data.append([
            log.created_at.strftime('%Y-%m-%d %H:%M:%S') if log.created_at else '',
            operator.real_name if operator else '系统',
            OPERATION_TYPES.get(log.operation_type, log.operation_type),
            log.operation_module or '',
            log.operation_desc or '',
            log.ip_address or ''
        ])
    
    if format == 'excel':
        output = export_to_excel(data, headers, '操作日志')
        if output:
            log_operation('export', 'log', '导出操作日志(Excel)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'操作日志_{datetime.now().strftime("%Y%m%d")}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        else:
            flash('导出失败：缺少openpyxl库', 'danger')
            return redirect(url_for('log.index'))
    
    elif format == 'word':
        output = export_to_word(data, headers, '操作日志')
        if output:
            log_operation('export', 'log', '导出操作日志(Word)')
            return send_file(
                output,
                as_attachment=True,
                download_name=f'操作日志_{datetime.now().strftime("%Y%m%d")}.docx',
                mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
        else:
            flash('导出失败：缺少python-docx库', 'danger')
            return redirect(url_for('log.index'))
    
    return redirect(url_for('log.index'))

@bp.route('/my-logs')
@login_required
def my_logs():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    query = OperationLog.query.filter_by(operator_id=current_user.id)
    
    pagination = query.order_by(OperationLog.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    context = {
        'pagination': pagination,
        'logs': pagination.items,
        'operation_types': OPERATION_TYPES,
    }
    
    return render_template('log/my_logs.html', **context)

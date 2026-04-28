from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Budget, Department, Requisition
from datetime import datetime
from config import Config

bp = Blueprint('budget', __name__, url_prefix='/budget')

@bp.route('/list')
@login_required
def list():
    year = request.args.get('year', type=int, default=datetime.now().year)
    
    if current_user.role and current_user.role.name in ['系统管理员', '行政管理员']:
        budgets = Budget.query.filter_by(year=year).all()
    else:
        budgets = Budget.query.filter_by(
            department_id=current_user.department_id,
            year=year
        ).all()
    
    departments = Department.query.all()
    years = db.session.query(Budget.year).distinct().order_by(Budget.year.desc()).all()
    years = [y[0] for y in years]
    if datetime.now().year not in years:
        years.insert(0, datetime.now().year)
    
    return render_template('budget/list.html', 
                          budgets=budgets, 
                          departments=departments,
                          years=years,
                          current_year=year)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限创建预算', 'danger')
        return redirect(url_for('budget.list'))
    
    if request.method == 'POST':
        department_id = request.form.get('department_id', type=int)
        year = request.form.get('year', type=int, default=datetime.now().year)
        total_amount = request.form.get('total_amount', type=float, default=0)
        
        existing = Budget.query.filter_by(
            department_id=department_id,
            year=year
        ).first()
        
        if existing:
            flash('该部门本年度预算已存在', 'danger')
            return redirect(url_for('budget.create'))
        
        budget = Budget(
            department_id=department_id,
            year=year,
            total_amount=total_amount,
            used_amount=0,
            remaining_amount=total_amount
        )
        db.session.add(budget)
        db.session.commit()
        
        flash('预算创建成功', 'success')
        return redirect(url_for('budget.list'))
    
    departments = Department.query.all()
    return render_template('budget/form.html', departments=departments, budget=None)

@bp.route('/<int:budget_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(budget_id):
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限编辑预算', 'danger')
        return redirect(url_for('budget.list'))
    
    budget = Budget.query.get_or_404(budget_id)
    
    if request.method == 'POST':
        total_amount = request.form.get('total_amount', type=float, default=0)
        
        if total_amount < budget.used_amount:
            flash(f'预算总额不能小于已使用金额({budget.used_amount|currency})', 'danger')
            return redirect(url_for('budget.edit', budget_id=budget_id))
        
        budget.total_amount = total_amount
        budget.remaining_amount = total_amount - budget.used_amount
        db.session.commit()
        
        flash('预算更新成功', 'success')
        return redirect(url_for('budget.list'))
    
    departments = Department.query.all()
    return render_template('budget/form.html', departments=departments, budget=budget)

@bp.route('/<int:budget_id>/view')
@login_required
def view(budget_id):
    budget = Budget.query.get_or_404(budget_id)
    
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        if budget.department_id != current_user.department_id:
            flash('您没有权限查看此预算', 'danger')
            return redirect(url_for('budget.list'))
    
    requisitions = Requisition.query.filter(
        Requisition.department_id == budget.department_id,
        Requisition.status == 'approved'
    ).all()
    
    total_approved = sum(req.total_amount for req in requisitions)
    
    usage_percentage = (budget.used_amount / budget.total_amount * 100) if budget.total_amount > 0 else 0
    
    return render_template('budget/view.html', 
                          budget=budget,
                          requisitions=requisitions,
                          total_approved=total_approved,
                          usage_percentage=usage_percentage)

@bp.route('/check_budget', methods=['POST'])
@login_required
def check_budget():
    department_id = request.form.get('department_id', type=int)
    estimated_amount = request.form.get('estimated_amount', type=float, default=0)
    
    if not department_id:
        return jsonify({'status': 'error', 'message': '请选择部门'})
    
    budget = Budget.query.filter_by(
        department_id=department_id,
        year=datetime.now().year
    ).first()
    
    if not budget:
        return jsonify({'status': 'warning', 'message': '该部门本年度暂无预算设置'})
    
    new_used = budget.used_amount + estimated_amount
    remaining = budget.total_amount - new_used
    
    if new_used > budget.total_amount:
        return jsonify({
            'status': 'danger',
            'message': f'预算不足！申请金额将超出年度预算总额。剩余预算：{budget.remaining_amount|currency}',
            'remaining': budget.remaining_amount,
            'estimated': estimated_amount
        })
    elif new_used > budget.total_amount * Config.BUDGET_DANGER_THRESHOLD:
        return jsonify({
            'status': 'warning',
            'message': f'预算预警：本次采购后，预算使用率将超过90%。剩余预算：{remaining|currency}',
            'remaining': remaining,
            'estimated': estimated_amount
        })
    elif new_used > budget.total_amount * Config.BUDGET_WARNING_THRESHOLD:
        return jsonify({
            'status': 'info',
            'message': f'预算提醒：本次采购后，预算使用率将超过70%。剩余预算：{remaining|currency}',
            'remaining': remaining,
            'estimated': estimated_amount
        })
    
    return jsonify({
        'status': 'ok',
        'message': '预算充足',
        'remaining': remaining,
        'estimated': estimated_amount
    })

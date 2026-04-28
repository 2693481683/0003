from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Requisition, RequisitionItem, Supply, Department, Budget, Approval, Message
from datetime import datetime
from config import Config

bp = Blueprint('requisition', __name__, url_prefix='/requisition')

@bp.route('/list')
@login_required
def list():
    status = request.args.get('status', '')
    
    query = Requisition.query
    
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        query = query.filter_by(creator_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    requisitions = query.order_by(Requisition.created_at.desc()).all()
    return render_template('requisition/list.html', requisitions=requisitions, status=status)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        title = request.form.get('title')
        reason = request.form.get('reason')
        priority = request.form.get('priority', 'normal')
        
        department_id = current_user.department_id
        if department_id:
            budget = Budget.query.filter_by(
                department_id=department_id,
                year=datetime.now().year
            ).first()
            
            if budget:
                estimated_amount = request.form.get('estimated_amount', type=float, default=0)
                new_used = budget.used_amount + estimated_amount
                
                if new_used > budget.total_amount * Config.BUDGET_DANGER_THRESHOLD:
                    if new_used > budget.total_amount:
                        flash('预算不足！申请金额将超出年度预算总额，请重新考虑采购计划。', 'danger')
                        return redirect(url_for('requisition.create'))
                    else:
                        flash(f'预算预警：本次采购后，预算使用率将超过90%，请注意控制支出。', 'warning')
        
        requisition = Requisition(
            title=title,
            department_id=department_id,
            creator_id=current_user.id,
            total_amount=0,
            status='pending',
            priority=priority,
            reason=reason
        )
        db.session.add(requisition)
        db.session.commit()
        
        supply_ids = request.form.getlist('supply_id[]')
        quantities = request.form.getlist('quantity[]')
        prices = request.form.getlist('price[]')
        remarks = request.form.getlist('remark[]')
        
        total_amount = 0
        for i, supply_id in enumerate(supply_ids):
            if supply_id and quantities[i]:
                supply = Supply.query.get(supply_id)
                quantity = int(quantities[i])
                price = float(prices[i]) if prices[i] else (supply.price if supply else 0)
                amount = quantity * price
                
                item = RequisitionItem(
                    requisition_id=requisition.id,
                    supply_id=supply_id,
                    supply_name=supply.name if supply else '',
                    specification=supply.specification if supply else '',
                    unit=supply.unit if supply else '',
                    quantity=quantity,
                    price=price,
                    amount=amount,
                    remark=remarks[i] if i < len(remarks) else ''
                )
                db.session.add(item)
                total_amount += amount
        
        requisition.total_amount = total_amount
        
        for i, step in enumerate(Config.APPROVAL_STEPS):
            approval = Approval(
                requisition_id=requisition.id,
                step=i + 1,
                status='pending'
            )
            db.session.add(approval)
        
        db.session.commit()
        
        for step in Config.APPROVAL_STEPS:
            from models import User, Role
            role = Role.query.filter_by(name=step['role']).first()
            if role:
                users = User.query.filter_by(role_id=role.id, is_active=True).all()
                for user in users:
                    msg = Message(
                        user_id=user.id,
                        title='新采购申请待审批',
                        content=f'有一份新的采购申请「{title}」需要您审批。',
                        message_type='approval',
                        related_id=requisition.id,
                        related_type='requisition'
                    )
                    db.session.add(msg)
        
        db.session.commit()
        flash('采购申请已提交，进入审批流程。', 'success')
        return redirect(url_for('requisition.list'))
    
    supplies = Supply.query.filter_by(is_active=True).all()
    departments = Department.query.all()
    return render_template('requisition/form.html', supplies=supplies, departments=departments, requisition=None)

@bp.route('/<int:requisition_id>/view')
@login_required
def view(requisition_id):
    requisition = Requisition.query.get_or_404(requisition_id)
    items = RequisitionItem.query.filter_by(requisition_id=requisition_id).all()
    approvals = Approval.query.filter_by(requisition_id=requisition_id).order_by(Approval.step).all()
    
    return render_template('requisition/view.html', requisition=requisition, items=items, approvals=approvals)

@bp.route('/<int:requisition_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(requisition_id):
    requisition = Requisition.query.get_or_404(requisition_id)
    
    if requisition.status != 'pending':
        flash('该申请已进入审批流程，无法修改。', 'danger')
        return redirect(url_for('requisition.view', requisition_id=requisition_id))
    
    if requisition.creator_id != current_user.id:
        flash('您没有权限修改此申请。', 'danger')
        return redirect(url_for('requisition.list'))
    
    if request.method == 'POST':
        requisition.title = request.form.get('title')
        requisition.reason = request.form.get('reason')
        requisition.priority = request.form.get('priority', 'normal')
        
        RequisitionItem.query.filter_by(requisition_id=requisition_id).delete()
        
        supply_ids = request.form.getlist('supply_id[]')
        quantities = request.form.getlist('quantity[]')
        prices = request.form.getlist('price[]')
        remarks = request.form.getlist('remark[]')
        
        total_amount = 0
        for i, supply_id in enumerate(supply_ids):
            if supply_id and quantities[i]:
                supply = Supply.query.get(supply_id)
                quantity = int(quantities[i])
                price = float(prices[i]) if prices[i] else (supply.price if supply else 0)
                amount = quantity * price
                
                item = RequisitionItem(
                    requisition_id=requisition.id,
                    supply_id=supply_id,
                    supply_name=supply.name if supply else '',
                    specification=supply.specification if supply else '',
                    unit=supply.unit if supply else '',
                    quantity=quantity,
                    price=price,
                    amount=amount,
                    remark=remarks[i] if i < len(remarks) else ''
                )
                db.session.add(item)
                total_amount += amount
        
        requisition.total_amount = total_amount
        db.session.commit()
        
        flash('采购申请已更新。', 'success')
        return redirect(url_for('requisition.view', requisition_id=requisition_id))
    
    supplies = Supply.query.filter_by(is_active=True).all()
    items = RequisitionItem.query.filter_by(requisition_id=requisition_id).all()
    return render_template('requisition/form.html', supplies=supplies, departments=[], requisition=requisition, items=items)

from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from models import db, Approval, Requisition, RequisitionItem, User, Role, Message, BatchApproval, Budget, MonthlyBudget
from datetime import datetime
from config import Config
from app import module_permission_required, log_operation
import uuid

bp = Blueprint('approval', __name__, url_prefix='/approval')

@bp.route('/pending')
@login_required
@module_permission_required('approval', 'view')
def pending():
    query = Approval.query.filter_by(
        approver_id=current_user.id,
        status='pending'
    )
    
    approvals = query.order_by(
        Requisition.is_urgent.desc(),
        Approval.created_at.asc()
    ).join(Requisition).all()
    
    pending_requisitions = []
    for approval in approvals:
        if approval.requisition:
            pending_requisitions.append({
                'approval': approval,
                'requisition': approval.requisition
            })
    
    return render_template('approval/pending.html', pending_requisitions=pending_requisitions)

@bp.route('/history')
@login_required
def history():
    query = Approval.query.filter_by(approver_id=current_user.id)
    query = query.filter(Approval.status != 'pending')
    
    approvals = query.order_by(Approval.created_at.desc()).all()
    
    history_list = []
    for approval in approvals:
        if approval.requisition:
            history_list.append({
                'approval': approval,
                'requisition': approval.requisition
            })
    
    return render_template('approval/history.html', history_list=history_list)

@bp.route('/batch', methods=['GET', 'POST'])
@login_required
@module_permission_required('approval', 'batch_approve')
def batch():
    if request.method == 'POST':
        action = request.form.get('action')
        comment = request.form.get('comment', '')
        requisition_ids = request.form.getlist('requisition_ids[]')
        
        if not requisition_ids:
            flash('请选择要审批的申请', 'danger')
            return redirect(url_for('approval.batch'))
        
        if action not in ['approve', 'reject']:
            flash('无效的操作', 'danger')
            return redirect(url_for('approval.batch'))
        
        if action == 'reject' and not comment:
            flash('批量驳回需要填写原因', 'danger')
            return redirect(url_for('approval.batch'))
        
        batch_id = f'BATCH-{datetime.now().strftime("%Y%m%d%H%M%S")}-{uuid.uuid4().hex[:4]}'
        
        processed_count = 0
        error_count = 0
        
        for req_id in requisition_ids:
            try:
                requisition = Requisition.query.get(req_id)
                if not requisition:
                    continue
                
                approval = Approval.query.filter_by(
                    requisition_id=req_id,
                    approver_id=current_user.id,
                    status='pending'
                ).first()
                
                if not approval:
                    error_count += 1
                    continue
                
                approval.batch_id = batch_id
                
                if action == 'approve':
                    approval.status = 'approved'
                    approval.comment = comment
                    approval.approved_at = datetime.utcnow()
                    
                    next_step = approval.step + 1
                    next_approval = Approval.query.filter_by(
                        requisition_id=req_id,
                        step=next_step
                    ).first()
                    
                    if next_approval:
                        next_step_config = None
                        for step in Config.APPROVAL_STEPS:
                            if step['step'] == next_step:
                                next_step_config = step
                                break
                        
                        if next_step_config:
                            role = Role.query.filter_by(name=next_step_config['role']).first()
                            if role:
                                users = User.query.filter_by(role_id=role.id, is_active=True).all()
                                for user in users:
                                    next_approval.approver_id = user.id
                                    msg = Message(
                                        user_id=user.id,
                                        title='采购申请待审批',
                                        content=f'采购申请「{requisition.title}」已通过上一级审批，需要您审批。',
                                        message_type='approval',
                                        related_id=requisition.id,
                                        related_type='requisition'
                                    )
                                    db.session.add(msg)
                                    break
                    else:
                        requisition.status = 'approved'
                        creator = User.query.get(requisition.creator_id)
                        if creator:
                            msg = Message(
                                user_id=creator.id,
                                title='采购申请已通过',
                                content=f'您的采购申请「{requisition.title}」已通过全部审批。',
                                message_type='system',
                                related_id=requisition.id,
                                related_type='requisition'
                            )
                            db.session.add(msg)
                else:
                    approval.status = 'rejected'
                    approval.comment = comment
                    approval.approved_at = datetime.utcnow()
                    requisition.status = 'rejected'
                    requisition.reject_reason = comment
                    requisition.reject_count = (requisition.reject_count or 0) + 1
                    
                    creator = User.query.get(requisition.creator_id)
                    if creator:
                        msg = Message(
                            user_id=creator.id,
                            title='采购申请被驳回',
                            content=f'您的采购申请「{requisition.title}」被驳回。驳回原因：{comment}',
                            message_type='system',
                            related_id=requisition.id,
                            related_type='requisition'
                        )
                        db.session.add(msg)
                
                processed_count += 1
                
            except Exception as e:
                db.session.rollback()
                error_count += 1
                continue
        
        batch_approval = BatchApproval(
            batch_id=batch_id,
            approver_id=current_user.id,
            requisition_ids=[int(r) for r in requisition_ids],
            action=action,
            comment=comment
        )
        db.session.add(batch_approval)
        
        try:
            db.session.commit()
            log_operation('approve' if action == 'approve' else 'reject', 'approval', 
                         f'批量审批 {processed_count} 条采购申请')
            flash(f'批量审批完成：成功 {processed_count} 条，失败 {error_count} 条', 'success' if processed_count > 0 else 'warning')
        except Exception as e:
            db.session.rollback()
            flash(f'批量审批失败：{str(e)}', 'danger')
        
        return redirect(url_for('approval.batch'))
    
    query = Approval.query.filter_by(
        approver_id=current_user.id,
        status='pending'
    )
    
    approvals = query.order_by(
        Requisition.is_urgent.desc(),
        Approval.created_at.asc()
    ).join(Requisition).all()
    
    pending_list = []
    for approval in approvals:
        if approval.requisition:
            pending_list.append({
                'approval': approval,
                'requisition': approval.requisition
            })
    
    return render_template('approval/batch.html', pending_list=pending_list)

@bp.route('/<int:approval_id>/approve', methods=['POST'])
@login_required
@module_permission_required('approval', 'approve')
def approve(approval_id):
    approval = Approval.query.get_or_404(approval_id)
    
    if approval.approver_id != current_user.id:
        flash('您没有权限审批此申请', 'danger')
        return redirect(url_for('approval.pending'))
    
    if approval.status != 'pending':
        flash('该申请已处理', 'warning')
        return redirect(url_for('approval.pending'))
    
    comment = request.form.get('comment', '')
    
    previous_approval = Approval.query.filter_by(
        requisition_id=approval.requisition_id,
        step=approval.step - 1
    ).first()
    
    if previous_approval and previous_approval.status != 'approved':
        flash('上一级审批尚未通过', 'warning')
        return redirect(url_for('approval.pending'))
    
    approval.status = 'approved'
    approval.comment = comment
    approval.approved_at = datetime.utcnow()
    
    requisition = Requisition.query.get(approval.requisition_id)
    
    next_step = approval.step + 1
    next_approval = Approval.query.filter_by(
        requisition_id=approval.requisition_id,
        step=next_step
    ).first()
    
    if next_approval:
        next_step_config = None
        for step in Config.APPROVAL_STEPS:
            if step['step'] == next_step:
                next_step_config = step
                break
        
        if next_step_config:
            role = Role.query.filter_by(name=next_step_config['role']).first()
            if role:
                users = User.query.filter_by(role_id=role.id, is_active=True).all()
                for user in users:
                    next_approval.approver_id = user.id
                    
                    msg = Message(
                        user_id=user.id,
                        title='采购申请待审批',
                        content=f'采购申请「{requisition.title}」已通过上一级审批，需要您审批。',
                        message_type='approval',
                        related_id=requisition.id,
                        related_type='requisition'
                    )
                    db.session.add(msg)
                    break
    else:
        requisition.status = 'approved'
        
        if requisition.department_id:
            budget = Budget.query.filter_by(
                department_id=requisition.department_id,
                year=datetime.now().year
            ).first()
            if budget and requisition.total_amount:
                budget.used_amount += requisition.total_amount
                budget.remaining_amount = budget.total_amount - budget.used_amount
                
                current_month = datetime.now().month
                monthly_budget = MonthlyBudget.query.filter_by(
                    annual_budget_id=budget.id,
                    month=current_month
                ).first()
                if monthly_budget:
                    monthly_budget.used_amount += requisition.total_amount
                    monthly_budget.remaining_amount = monthly_budget.allocated_amount - monthly_budget.used_amount
        
        creator = User.query.get(requisition.creator_id)
        if creator:
            msg = Message(
                user_id=creator.id,
                title='采购申请已通过',
                content=f'您的采购申请「{requisition.title}」已通过全部审批。',
                message_type='system',
                related_id=requisition.id,
                related_type='requisition'
            )
            db.session.add(msg)
    
    log_operation('approve', 'approval', f'审批通过采购申请: {requisition.title}')
    db.session.commit()
    flash('审批通过', 'success')
    return redirect(url_for('approval.pending'))

@bp.route('/<int:approval_id>/reject', methods=['POST'])
@login_required
@module_permission_required('approval', 'reject')
def reject(approval_id):
    approval = Approval.query.get_or_404(approval_id)
    
    if approval.approver_id != current_user.id:
        flash('您没有权限审批此申请', 'danger')
        return redirect(url_for('approval.pending'))
    
    if approval.status != 'pending':
        flash('该申请已处理', 'warning')
        return redirect(url_for('approval.pending'))
    
    comment = request.form.get('comment', '')
    if not comment:
        flash('驳回原因不能为空', 'danger')
        return redirect(url_for('approval.view', approval_id=approval_id))
    
    approval.status = 'rejected'
    approval.comment = comment
    approval.approved_at = datetime.utcnow()
    
    requisition = Requisition.query.get(approval.requisition_id)
    requisition.status = 'rejected'
    requisition.reject_reason = comment
    requisition.reject_count = (requisition.reject_count or 0) + 1
    
    creator = User.query.get(requisition.creator_id)
    if creator:
        msg = Message(
            user_id=creator.id,
            title='采购申请被驳回',
            content=f'您的采购申请「{requisition.title}」被驳回。驳回原因：{comment}\n\n请修改后重新提交。',
            message_type='system',
            related_id=requisition.id,
            related_type='requisition'
        )
        db.session.add(msg)
    
    log_operation('reject', 'approval', f'驳回采购申请: {requisition.title}')
    db.session.commit()
    flash('已驳回申请，申请人可修改后重新提交', 'warning')
    return redirect(url_for('approval.pending'))

@bp.route('/requisition/<int:requisition_id>/resubmit', methods=['GET', 'POST'])
@login_required
def resubmit(requisition_id):
    requisition = Requisition.query.get_or_404(requisition_id)
    
    if requisition.creator_id != current_user.id:
        flash('您没有权限修改此申请', 'danger')
        return redirect(url_for('requisition.list'))
    
    if requisition.status != 'rejected':
        flash('只有被驳回的申请才能修改后重新提交', 'warning')
        return redirect(url_for('requisition.list'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        reason = request.form.get('reason')
        is_urgent = request.form.get('is_urgent') == 'on'
        
        requisition.title = title
        requisition.reason = reason
        requisition.is_urgent = is_urgent
        requisition.status = 'draft'
        requisition.reject_reason = None
        
        log_operation('update', 'requisition', f'修改并准备重新提交采购申请: {title}')
        db.session.commit()
        flash('申请已修改，可重新提交', 'success')
        return redirect(url_for('requisition.view', requisition_id=requisition.id))
    
    items = RequisitionItem.query.filter_by(requisition_id=requisition.id).all()
    
    return render_template('requisition/resubmit.html', requisition=requisition, items=items)

@bp.route('/<int:approval_id>/view')
@login_required
def view(approval_id):
    approval = Approval.query.get_or_404(approval_id)
    requisition = Requisition.query.get(approval.requisition_id)
    
    items = RequisitionItem.query.filter_by(requisition_id=requisition.id).all()
    
    all_approvals = Approval.query.filter_by(
        requisition_id=requisition.id
    ).order_by(Approval.step).all()
    
    return render_template('approval/view.html', 
                          approval=approval, 
                          requisition=requisition, 
                          items=items,
                          all_approvals=all_approvals)

@bp.route('/all')
@login_required
@module_permission_required('approval', 'view')
def all_approvals():
    approvals = Approval.query.order_by(Approval.created_at.desc()).all()
    
    approval_list = []
    for approval in approvals:
        if approval.requisition:
            approval_list.append({
                'approval': approval,
                'requisition': approval.requisition
            })
    
    return render_template('approval/all.html', approval_list=approval_list)

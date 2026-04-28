from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Approval, Requisition, User, Role, Message
from datetime import datetime
from config import Config

bp = Blueprint('approval', __name__, url_prefix='/approval')

@bp.route('/pending')
@login_required
def pending():
    query = Approval.query.filter_by(
        approver_id=current_user.id,
        status='pending'
    )
    
    approvals = query.order_by(Approval.created_at.desc()).all()
    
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

@bp.route('/<int:approval_id>/approve', methods=['POST'])
@login_required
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
    
    db.session.commit()
    flash('审批通过', 'success')
    return redirect(url_for('approval.pending'))

@bp.route('/<int:approval_id>/reject', methods=['POST'])
@login_required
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
    
    db.session.commit()
    flash('已驳回申请', 'warning')
    return redirect(url_for('approval.pending'))

@bp.route('/<int:approval_id>/view')
@login_required
def view(approval_id):
    approval = Approval.query.get_or_404(approval_id)
    requisition = Requisition.query.get(approval.requisition_id)
    
    from models import RequisitionItem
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
def all_approvals():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限查看此页面', 'danger')
        return redirect(url_for('index'))
    
    approvals = Approval.query.order_by(Approval.created_at.desc()).all()
    
    approval_list = []
    for approval in approvals:
        if approval.requisition:
            approval_list.append({
                'approval': approval,
                'requisition': approval.requisition
            })
    
    return render_template('approval/all.html', approval_list=approval_list)

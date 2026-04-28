from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from models import db, Message
from datetime import datetime

bp = Blueprint('message', __name__, url_prefix='/message')

@bp.route('/list')
@login_required
def list():
    is_read = request.args.get('is_read', '')
    
    query = Message.query.filter_by(user_id=current_user.id)
    
    if is_read == '0':
        query = query.filter_by(is_read=False)
    elif is_read == '1':
        query = query.filter_by(is_read=True)
    
    messages = query.order_by(Message.created_at.desc()).all()
    
    unread_count = Message.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return render_template('message/list.html', 
                          messages=messages,
                          is_read=is_read,
                          unread_count=unread_count)

@bp.route('/<int:message_id>/view')
@login_required
def view(message_id):
    message = Message.query.get_or_404(message_id)
    
    if message.user_id != current_user.id:
        flash('您没有权限查看此消息', 'danger')
        return redirect(url_for('message.list'))
    
    if not message.is_read:
        message.is_read = True
        message.read_at = datetime.utcnow()
        db.session.commit()
    
    return render_template('message/view.html', message=message)

@bp.route('/<int:message_id>/mark_read', methods=['POST'])
@login_required
def mark_read(message_id):
    message = Message.query.get_or_404(message_id)
    
    if message.user_id != current_user.id:
        return jsonify({'status': 'error', 'message': '您没有权限操作此消息'})
    
    message.is_read = True
    message.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'status': 'success', 'message': '已标记为已读'})

@bp.route('/<int:message_id>/mark_unread', methods=['POST'])
@login_required
def mark_unread(message_id):
    message = Message.query.get_or_404(message_id)
    
    if message.user_id != current_user.id:
        return jsonify({'status': 'error', 'message': '您没有权限操作此消息'})
    
    message.is_read = False
    db.session.commit()
    
    return jsonify({'status': 'success', 'message': '已标记为未读'})

@bp.route('/mark_all_read', methods=['POST'])
@login_required
def mark_all_read():
    messages = Message.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).all()
    
    for message in messages:
        message.is_read = True
        message.read_at = datetime.utcnow()
    
    db.session.commit()
    
    flash(f'已将 {len(messages)} 条消息标记为已读', 'success')
    return redirect(url_for('message.list'))

@bp.route('/<int:message_id>/delete', methods=['POST'])
@login_required
def delete(message_id):
    message = Message.query.get_or_404(message_id)
    
    if message.user_id != current_user.id:
        flash('您没有权限删除此消息', 'danger')
        return redirect(url_for('message.list'))
    
    db.session.delete(message)
    db.session.commit()
    
    flash('消息已删除', 'success')
    return redirect(url_for('message.list'))

@bp.route('/unread_count')
@login_required
def unread_count():
    count = Message.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'count': count})

@bp.route('/recent')
@login_required
def recent():
    messages = Message.query.filter_by(
        user_id=current_user.id
    ).order_by(Message.created_at.desc()).limit(10).all()
    
    return jsonify({
        'messages': [{
            'id': m.id,
            'title': m.title,
            'content': m.content[:100] + '...' if len(m.content) > 100 else m.content,
            'is_read': m.is_read,
            'created_at': m.created_at.strftime('%Y-%m-%d %H:%M'),
            'message_type': m.message_type
        } for m in messages]
    })

def send_message(user_id, title, content, message_type='system', related_id=None, related_type=None):
    message = Message(
        user_id=user_id,
        title=title,
        content=content,
        message_type=message_type,
        related_id=related_id,
        related_type=related_type
    )
    db.session.add(message)
    db.session.commit()
    return message

def send_bulk_message(user_ids, title, content, message_type='system'):
    messages = []
    for user_id in user_ids:
        message = Message(
            user_id=user_id,
            title=title,
            content=content,
            message_type=message_type
        )
        messages.append(message)
    
    db.session.bulk_save_objects(messages)
    db.session.commit()
    return len(messages)

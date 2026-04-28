from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, User, Role, Department
from werkzeug.security import generate_password_hash

bp = Blueprint('auth', __name__, url_prefix='/auth')

@bp.route('/profile')
@login_required
def profile():
    return render_template('auth/profile.html')

@bp.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if not current_user.check_password(old_password):
            flash('原密码错误', 'danger')
            return redirect(url_for('auth.change_password'))
        
        if new_password != confirm_password:
            flash('两次输入的新密码不一致', 'danger')
            return redirect(url_for('auth.change_password'))
        
        if len(new_password) < 6:
            flash('密码长度不能少于6位', 'danger')
            return redirect(url_for('auth.change_password'))
        
        current_user.set_password(new_password)
        db.session.commit()
        flash('密码修改成功', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/change_password.html')

@bp.route('/users')
@login_required
def users():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('index'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('auth/users.html', users=users)

@bp.route('/user/create', methods=['GET', 'POST'])
@login_required
def user_create():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        real_name = request.form.get('real_name')
        password = request.form.get('password')
        email = request.form.get('email')
        phone = request.form.get('phone')
        role_id = request.form.get('role_id')
        department_id = request.form.get('department_id')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('auth.user_create'))
        
        user = User(
            username=username,
            real_name=real_name,
            email=email,
            phone=phone,
            role_id=role_id or None,
            department_id=department_id or None
        )
        user.set_password(password or '123456')
        db.session.add(user)
        db.session.commit()
        flash('用户创建成功', 'success')
        return redirect(url_for('auth.users'))
    
    roles = Role.query.all()
    departments = Department.query.all()
    return render_template('auth/user_form.html', roles=roles, departments=departments, user=None)

@bp.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
def user_edit(user_id):
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.real_name = request.form.get('real_name')
        user.email = request.form.get('email')
        user.phone = request.form.get('phone')
        user.role_id = request.form.get('role_id') or None
        user.department_id = request.form.get('department_id') or None
        user.is_active = request.form.get('is_active') == 'on'
        
        new_password = request.form.get('new_password')
        if new_password:
            if len(new_password) >= 6:
                user.set_password(new_password)
            else:
                flash('密码长度不能少于6位', 'danger')
                return redirect(url_for('auth.user_edit', user_id=user_id))
        
        db.session.commit()
        flash('用户信息更新成功', 'success')
        return redirect(url_for('auth.users'))
    
    roles = Role.query.all()
    departments = Department.query.all()
    return render_template('auth/user_form.html', roles=roles, departments=departments, user=user)

@bp.route('/departments')
@login_required
def departments():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('index'))
    
    departments = Department.query.order_by(Department.code).all()
    return render_template('auth/departments.html', departments=departments)

@bp.route('/department/create', methods=['GET', 'POST'])
@login_required
def department_create():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('auth.department_create'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        code = request.form.get('code')
        parent_id = request.form.get('parent_id')
        
        if Department.query.filter_by(code=code).first():
            flash('部门编码已存在', 'danger')
            return redirect(url_for('auth.department_create'))
        
        dept = Department(
            name=name,
            code=code,
            parent_id=parent_id or None
        )
        db.session.add(dept)
        db.session.commit()
        flash('部门创建成功', 'success')
        return redirect(url_for('auth.departments'))
    
    departments = Department.query.all()
    return render_template('auth/department_form.html', departments=departments, department=None)

@bp.route('/department/<int:dept_id>/edit', methods=['GET', 'POST'])
@login_required
def department_edit(dept_id):
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限访问此页面', 'danger')
        return redirect(url_for('index'))
    
    dept = Department.query.get_or_404(dept_id)
    
    if request.method == 'POST':
        dept.name = request.form.get('name')
        dept.code = request.form.get('code')
        dept.parent_id = request.form.get('parent_id') or None
        
        db.session.commit()
        flash('部门信息更新成功', 'success')
        return redirect(url_for('auth.departments'))
    
    departments = Department.query.filter(Department.id != dept_id).all()
    return render_template('auth/department_form.html', departments=departments, department=dept)

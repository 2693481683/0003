from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from datetime import datetime, date, timedelta
from functools import wraps
from config import Config
from models import db, User, Role, Department, Supply, SupplyCategory, Budget, Requisition, RequisitionItem, Approval, Usage, Transfer, Repair, Scapping, Stocktaking, StocktakingItem, InspectionRule, Inspection, Message

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录后再访问此页面'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def role_required(*role_names):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role and current_user.role.name not in role_names:
                flash('您没有权限访问此页面', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_unread_messages():
    if current_user.is_authenticated:
        return Message.query.filter_by(user_id=current_user.id, is_read=False).count()
    return 0

@app.context_processor
def inject_unread_messages():
    return dict(unread_messages=get_unread_messages)

@app.route('/')
@login_required
def index():
    today = date.today()
    
    total_supplies = Supply.query.filter_by(is_active=True).count()
    low_stock = Supply.query.filter(Supply.current_stock <= Supply.min_stock, Supply.is_active==True).count()
    pending_requisitions = Requisition.query.filter_by(status='pending').count()
    pending_approvals = 0
    if current_user.role:
        if current_user.role.name == '部门负责人':
            pending_approvals = Approval.query.join(Requisition).filter(
                Approval.approver_id == current_user.id,
                Approval.status == 'pending',
                Approval.step == 1
            ).count()
        elif current_user.role.name in ['行政管理员', '系统管理员']:
            pending_approvals = Approval.query.filter(
                Approval.approver_id == current_user.id,
                Approval.status == 'pending'
            ).count()
    
    upcoming_inspections = Inspection.query.filter(
        Inspection.next_inspection_date >= today,
        Inspection.next_inspection_date <= today + timedelta(days=7)
    ).count()
    
    budget_info = None
    if current_user.department_id:
        budget = Budget.query.filter_by(
            department_id=current_user.department_id,
            year=datetime.now().year
        ).first()
        if budget:
            budget_info = {
                'total': budget.total_amount,
                'used': budget.used_amount,
                'remaining': budget.remaining_amount,
                'percentage': round((budget.used_amount / budget.total_amount * 100), 2) if budget.total_amount > 0 else 0
            }
    
    recent_messages = Message.query.filter_by(
        user_id=current_user.id
    ).order_by(Message.created_at.desc()).limit(5).all()
    
    return render_template('index.html',
        total_supplies=total_supplies,
        low_stock=low_stock,
        pending_requisitions=pending_requisitions,
        pending_approvals=pending_approvals,
        upcoming_inspections=upcoming_inspections,
        budget_info=budget_info,
        recent_messages=recent_messages
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('账户已被禁用，请联系管理员', 'danger')
                return redirect(url_for('login'))
            login_user(user)
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('login'))

from routes import auth, supply, requisition, approval, inventory, budget, stocktaking, inspection, message

app.register_blueprint(auth.bp)
app.register_blueprint(supply.bp)
app.register_blueprint(requisition.bp)
app.register_blueprint(approval.bp)
app.register_blueprint(inventory.bp)
app.register_blueprint(budget.bp)
app.register_blueprint(stocktaking.bp)
app.register_blueprint(inspection.bp)
app.register_blueprint(message.bp)

@app.template_filter('currency')
def format_currency(value):
    if value is None:
        return '¥0.00'
    return f'¥{value:,.2f}'

@app.template_filter('datetime')
def format_datetime(value, format='%Y-%m-%d %H:%M'):
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    return value.strftime(format)

@app.template_filter('status_badge')
def status_badge(status):
    badge_classes = {
        'pending': 'warning',
        'approved': 'success',
        'rejected': 'danger',
        'in_use': 'primary',
        'returned': 'info',
        'draft': 'secondary',
        'completed': 'success',
        'processing': 'info'
    }
    return badge_classes.get(status, 'secondary')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)

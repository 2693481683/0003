from flask import Flask, render_template, redirect, url_for, request, flash, jsonify, send_file, make_response
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from datetime import datetime, date, timedelta
from functools import wraps
from io import BytesIO
import os
import uuid
import json

from config import Config
from models import db, User, Role, Department, Supply, SupplyCategory, Budget, MonthlyBudget, BudgetCarryover
from models import Requisition, RequisitionItem, Approval, BatchApproval, Usage, Transfer, Repair, Scapping
from models import Stocktaking, StocktakingItem, InspectionRule, Inspection, Message, OperationLog, AssetCodeSequence
from models import PERMISSIONS_CONFIG, SUPPLY_TYPES, OPERATION_TYPES

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录后再访问此页面'

QR_CODE_DIR = os.path.join(app.root_path, 'static', 'qrcodes')
if not os.path.exists(QR_CODE_DIR):
    os.makedirs(QR_CODE_DIR)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def module_permission_required(module, action):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if not current_user.has_permission(module, action):
                flash('您没有权限执行此操作', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def log_operation(operation_type, operation_module, operation_desc, target_id=None, target_type=None, old_value=None, new_value=None):
    try:
        log = OperationLog(
            operator_id=current_user.id if current_user.is_authenticated else None,
            operation_type=operation_type,
            operation_module=operation_module,
            operation_desc=operation_desc[:500],
            target_id=target_id,
            target_type=target_type,
            old_value=old_value,
            new_value=new_value,
            ip_address=request.remote_addr if request else None,
            user_agent=request.user_agent.string if request else None
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"操作日志记录失败: {e}")
        db.session.rollback()

def generate_asset_code():
    current_year = datetime.now().year
    sequence = AssetCodeSequence.query.filter_by(year=current_year).first()
    
    if not sequence:
        sequence = AssetCodeSequence(year=current_year, last_number=0)
        db.session.add(sequence)
        db.session.flush()
    
    sequence.last_number += 1
    asset_code = f'AST-{current_year}-{sequence.last_number:04d}'
    
    return asset_code

def generate_qr_code(asset_code, supply_id=None):
    try:
        import qrcode
        from PIL import Image
        
        if supply_id:
            qr_data = json.dumps({
                'asset_code': asset_code,
                'supply_id': supply_id,
                'type': 'supply',
                'timestamp': datetime.now().isoformat()
            })
        else:
            qr_data = asset_code
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        filename = f'{asset_code}_{uuid.uuid4().hex[:8]}.png'
        filepath = os.path.join(QR_CODE_DIR, filename)
        img.save(filepath)
        
        return os.path.join('static', 'qrcodes', filename)
    except ImportError:
        return None
    except Exception as e:
        print(f"二维码生成失败: {e}")
        return None

def check_low_stock_alerts():
    low_stock_supplies = Supply.query.filter(
        Supply.current_stock <= Supply.min_stock,
        Supply.is_active == True
    ).all()
    
    for supply in low_stock_supplies:
        existing_message = Message.query.filter(
            Message.user_id == None,
            Message.title.contains('库存预警'),
            Message.title.contains(supply.name),
            Message.created_at >= datetime.now() - timedelta(hours=24)
        ).first()
        
        if not existing_message:
            admin_role = Role.query.filter_by(name='超级管理员').first()
            finance_role = Role.query.filter_by(name='财务审核员').first()
            
            admin_ids = []
            if admin_role:
                admin_ids.extend([u.id for u in admin_role.users if u.is_active])
            if finance_role:
                admin_ids.extend([u.id for u in finance_role.users if u.is_active])
            
            for user_id in set(admin_ids):
                message = Message(
                    user_id=user_id,
                    title=f'库存预警: {supply.name} 库存不足',
                    content=f'物资 {supply.name} (资产编码: {supply.asset_code}) 当前库存 {supply.current_stock} 已低于最低阈值 {supply.min_stock}，请及时补充。',
                    message_type='inventory_alert',
                    is_read=False,
                    related_id=supply.id,
                    related_type='supply'
                )
                db.session.add(message)
            db.session.commit()

def get_unread_messages():
    if current_user.is_authenticated:
        return Message.query.filter_by(user_id=current_user.id, is_read=False).count()
    return 0

@app.context_processor
def inject_context():
    return dict(
        unread_messages=get_unread_messages,
        SUPPLY_TYPES=SUPPLY_TYPES,
        OPERATION_TYPES=OPERATION_TYPES
    )

@app.route('/')
@login_required
def index():
    today = date.today()
    
    total_supplies = Supply.query.filter_by(is_active=True).count()
    low_stock = Supply.query.filter(
        Supply.current_stock <= Supply.min_stock,
        Supply.is_active == True
    ).count()
    pending_requisitions = Requisition.query.filter(Requisition.status.in_(['pending', 'reviewing'])).count()
    pending_approvals = 0
    
    if current_user.role:
        if current_user.role.name == '部门管理员':
            pending_approvals = Approval.query.join(Requisition).filter(
                Approval.approver_id == current_user.id,
                Approval.status == 'pending',
                Approval.step == 1
            ).count()
        elif current_user.role.name in ['财务审核员', '超级管理员']:
            pending_approvals = Approval.query.filter(
                Approval.approver_id == current_user.id,
                Approval.status == 'pending'
            ).count()
    
    upcoming_inspections = Inspection.query.filter(
        Inspection.next_inspection_date >= today,
        Inspection.next_inspection_date <= today + timedelta(days=7)
    ).count()
    
    budget_info = None
    monthly_budgets = []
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
                'carryover': budget.carryover_amount,
                'percentage': round((budget.used_amount / budget.total_amount * 100), 2) if budget.total_amount > 0 else 0
            }
            monthly_budgets = MonthlyBudget.query.filter_by(
                annual_budget_id=budget.id
            ).order_by(MonthlyBudget.month).all()
    
    recent_messages = Message.query.filter_by(
        user_id=current_user.id
    ).order_by(Message.created_at.desc()).limit(5).all()
    
    recent_operations = OperationLog.query.filter_by(
        operator_id=current_user.id
    ).order_by(OperationLog.created_at.desc()).limit(10).all()
    
    supply_by_type = {}
    for type_key in SUPPLY_TYPES.keys():
        count = Supply.query.join(SupplyCategory).filter(
            SupplyCategory.type == type_key,
            Supply.is_active == True
        ).count()
        supply_by_type[type_key] = count
    
    check_low_stock_alerts()
    
    return render_template('index.html',
        total_supplies=total_supplies,
        low_stock=low_stock,
        pending_requisitions=pending_requisitions,
        pending_approvals=pending_approvals,
        upcoming_inspections=upcoming_inspections,
        budget_info=budget_info,
        monthly_budgets=monthly_budgets,
        recent_messages=recent_messages,
        recent_operations=recent_operations,
        supply_by_type=supply_by_type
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
            log_operation('login', 'auth', f'用户 {user.username} 登录系统')
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    log_operation('logout', 'auth', f'用户 {current_user.username} 退出系统')
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('login'))

from routes import auth, supply, requisition, approval, inventory, budget, stocktaking, inspection, message, report, log

app.register_blueprint(auth.bp, url_prefix='/auth')
app.register_blueprint(supply.bp, url_prefix='/supply')
app.register_blueprint(requisition.bp, url_prefix='/requisition')
app.register_blueprint(approval.bp, url_prefix='/approval')
app.register_blueprint(inventory.bp, url_prefix='/inventory')
app.register_blueprint(budget.bp, url_prefix='/budget')
app.register_blueprint(stocktaking.bp, url_prefix='/stocktaking')
app.register_blueprint(inspection.bp, url_prefix='/inspection')
app.register_blueprint(message.bp, url_prefix='/message')
app.register_blueprint(report.bp, url_prefix='/report')
app.register_blueprint(log.bp, url_prefix='/log')

@app.route('/api/scan-qr', methods=['POST'])
@login_required
def scan_qr_api():
    try:
        data = request.get_json()
        qr_content = data.get('content', '')
        
        try:
            qr_data = json.loads(qr_content)
            if qr_data.get('type') == 'supply' and qr_data.get('supply_id'):
                supply = Supply.query.get(qr_data.get('supply_id'))
                if supply:
                    return jsonify({
                        'success': True,
                        'type': 'supply',
                        'supply': {
                            'id': supply.id,
                            'name': supply.name,
                            'asset_code': supply.asset_code,
                            'code': supply.code,
                            'specification': supply.specification,
                            'unit': supply.unit,
                            'current_stock': supply.current_stock,
                            'min_stock': supply.min_stock,
                            'location': supply.location,
                            'price': supply.price
                        }
                    })
        except json.JSONDecodeError:
            if qr_content.startswith('AST-'):
                supply = Supply.query.filter_by(asset_code=qr_content).first()
                if supply:
                    return jsonify({
                        'success': True,
                        'type': 'supply',
                        'supply': {
                            'id': supply.id,
                            'name': supply.name,
                            'asset_code': supply.asset_code,
                            'code': supply.code,
                            'specification': supply.specification,
                            'unit': supply.unit,
                            'current_stock': supply.current_stock,
                            'min_stock': supply.min_stock,
                            'location': supply.location,
                            'price': supply.price
                        }
                    })
        
        return jsonify({'success': False, 'message': '未找到对应物资'})
    
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/quick-action', methods=['POST'])
@login_required
def quick_action_api():
    try:
        data = request.get_json()
        action = data.get('action')
        supply_id = data.get('supply_id')
        quantity = int(data.get('quantity', 1))
        remark = data.get('remark', '')
        
        supply = Supply.query.get(supply_id)
        if not supply:
            return jsonify({'success': False, 'message': '物资不存在'})
        
        if action == 'usage':
            if supply.current_stock < quantity:
                return jsonify({'success': False, 'message': '库存不足'})
            
            usage = Usage(
                supply_id=supply.id,
                user_id=current_user.id,
                department_id=current_user.department_id,
                quantity=quantity,
                purpose='快捷领用',
                status='in_use',
                remark=remark
            )
            db.session.add(usage)
            supply.current_stock -= quantity
            db.session.commit()
            
            log_operation('usage', 'inventory', f'快捷领用 {supply.name} x{quantity}')
            return jsonify({'success': True, 'message': '领用成功'})
        
        elif action == 'return':
            usages = Usage.query.filter_by(
                supply_id=supply.id,
                user_id=current_user.id,
                status='in_use'
            ).all()
            
            if not usages:
                return jsonify({'success': False, 'message': '没有在使用中的该物资'})
            
            total_using = sum(u.quantity for u in usages)
            if total_using < quantity:
                return jsonify({'success': False, 'message': f'最多只能归还 {total_using}'})
            
            remaining = quantity
            for usage in usages:
                if remaining <= 0:
                    break
                if usage.quantity <= remaining:
                    usage.status = 'returned'
                    usage.return_date = datetime.now()
                    supply.current_stock += usage.quantity
                    remaining -= usage.quantity
                else:
                    usage.quantity -= remaining
                    supply.current_stock += remaining
                    remaining = 0
            
            db.session.commit()
            log_operation('return', 'inventory', f'快捷归还 {supply.name} x{quantity}')
            return jsonify({'success': True, 'message': '归还成功'})
        
        return jsonify({'success': False, 'message': '未知操作'})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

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
        'processing': 'info',
        'reviewing': 'warning',
        'cancelled': 'danger',
        'archived': 'secondary',
        'urgent': 'danger'
    }
    return badge_classes.get(status, 'secondary')

@app.template_filter('operation_type_name')
def operation_type_name(op_type):
    return OPERATION_TYPES.get(op_type, op_type)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)

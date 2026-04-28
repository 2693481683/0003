from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import json

db = SQLAlchemy()

PERMISSIONS_CONFIG = {
    '超级管理员': {
        'dashboard': ['view'],
        'supply': ['view', 'create', 'edit', 'delete', 'in_stock'],
        'requisition': ['view', 'create', 'edit', 'delete', 'approve'],
        'approval': ['view', 'approve', 'reject', 'batch_approve'],
        'usage': ['view', 'create', 'edit', 'return'],
        'transfer': ['view', 'create', 'edit'],
        'repair': ['view', 'create', 'edit'],
        'scapping': ['view', 'create', 'edit', 'approve'],
        'stocktaking': ['view', 'create', 'edit', 'submit'],
        'inspection': ['view', 'create', 'edit'],
        'budget': ['view', 'create', 'edit', 'delete', 'carryover'],
        'user': ['view', 'create', 'edit', 'delete'],
        'department': ['view', 'create', 'edit', 'delete'],
        'category': ['view', 'create', 'edit', 'delete'],
        'inspection_rule': ['view', 'create', 'edit', 'delete'],
        'log': ['view'],
        'report': ['view', 'export'],
        'message': ['view', 'send'],
    },
    '部门管理员': {
        'dashboard': ['view'],
        'supply': ['view'],
        'requisition': ['view', 'create', 'edit'],
        'approval': ['view', 'approve', 'reject'],
        'usage': ['view', 'create', 'edit', 'return'],
        'transfer': ['view'],
        'repair': ['view', 'create'],
        'scapping': ['view', 'create'],
        'stocktaking': ['view'],
        'inspection': ['view'],
        'budget': ['view'],
        'report': ['view'],
        'message': ['view'],
    },
    '财务审核员': {
        'dashboard': ['view'],
        'supply': ['view'],
        'requisition': ['view'],
        'approval': ['view', 'approve', 'reject', 'batch_approve'],
        'usage': ['view'],
        'transfer': ['view'],
        'repair': ['view'],
        'scapping': ['view'],
        'stocktaking': ['view'],
        'inspection': ['view'],
        'budget': ['view', 'create', 'edit', 'carryover'],
        'report': ['view', 'export'],
        'message': ['view'],
    },
    '普通教职工': {
        'dashboard': ['view'],
        'supply': ['view'],
        'requisition': ['view', 'create', 'edit'],
        'usage': ['view', 'create', 'edit', 'return'],
        'message': ['view'],
    }
}

SUPPLY_TYPES = {
    'stationery': {'name': '文具', 'icon': 'bi-pencil'},
    'consumable': {'name': '耗材', 'icon': 'bi-droplet'},
    'equipment': {'name': '设备', 'icon': 'bi-laptop'},
    'furniture': {'name': '家具', 'icon': 'bi-door-open'},
}

class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    permissions_json = db.Column(db.Text, default='{}')
    is_system = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    users = db.relationship('User', backref='role', lazy=True)

    @property
    def permissions(self):
        try:
            return json.loads(self.permissions_json) if self.permissions_json else {}
        except:
            return {}

    @permissions.setter
    def permissions(self, value):
        self.permissions_json = json.dumps(value, ensure_ascii=False)

    def has_permission(self, module, action):
        if self.name == '超级管理员':
            return True
        perms = self.permissions
        return module in perms and action in perms.get(module, [])

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    parent = db.relationship('Department', remote_side=[id], backref='children')
    users = db.relationship('User', backref='department', lazy=True)
    budgets = db.relationship('Budget', backref='department', lazy=True)
    requisitions = db.relationship('Requisition', backref='department', lazy=True)
    monthly_budgets = db.relationship('MonthlyBudget', backref='department', lazy=True)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    real_name = db.Column(db.String(80))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    employee_no = db.Column(db.String(50))
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    requisitions_created = db.relationship('Requisition', backref='creator', foreign_keys='Requisition.creator_id')
    approvals = db.relationship('Approval', backref='approver', lazy=True)
    usages = db.relationship('Usage', backref='user', lazy=True)
    inspections = db.relationship('Inspection', backref='inspector', lazy=True)
    messages = db.relationship('Message', backref='user', lazy=True)
    operation_logs = db.relationship('OperationLog', backref='operator', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_permission(self, module, action):
        if not self.role:
            return False
        return self.role.has_permission(module, action)

class SupplyCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True)
    type = db.Column(db.String(50), default='consumable')
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('supply_category.id'))
    min_stock_default = db.Column(db.Integer, default=10)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    parent = db.relationship('SupplyCategory', remote_side=[id], backref='children')
    supplies = db.relationship('Supply', backref='category', lazy=True)
    inspection_rules = db.relationship('InspectionRule', backref='category', lazy=True)

    @property
    def type_info(self):
        return SUPPLY_TYPES.get(self.type, {'name': '未知', 'icon': 'bi-question'})

class Supply(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(50), unique=True)
    asset_code = db.Column(db.String(50), unique=True)
    qr_code_path = db.Column(db.String(500))
    category_id = db.Column(db.Integer, db.ForeignKey('supply_category.id'))
    specification = db.Column(db.String(100))
    unit = db.Column(db.String(20))
    price = db.Column(db.Float, default=0)
    min_stock = db.Column(db.Integer, default=10)
    max_stock = db.Column(db.Integer, default=1000)
    current_stock = db.Column(db.Integer, default=0)
    location = db.Column(db.String(100))
    description = db.Column(db.Text)
    manufacturer = db.Column(db.String(200))
    model = db.Column(db.String(100))
    purchase_date = db.Column(db.Date)
    warranty_expiry = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    requisition_items = db.relationship('RequisitionItem', backref='supply', lazy=True)
    in_records = db.relationship('InRecord', backref='supply', lazy=True)
    usages = db.relationship('Usage', backref='supply', lazy=True)
    transfers = db.relationship('Transfer', backref='supply', lazy=True)
    repairs = db.relationship('Repair', backref='supply', lazy=True)
    scappings = db.relationship('Scapping', backref='supply', lazy=True)
    stocktakings = db.relationship('StocktakingItem', backref='supply', lazy=True)
    inspections = db.relationship('Inspection', backref='supply', lazy=True)

    @property
    def is_low_stock(self):
        return self.current_stock <= self.min_stock

    @property
    def type_info(self):
        if self.category:
            return self.category.type_info
        return {'name': '未知', 'icon': 'bi-question'}

class AssetCodeSequence(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    prefix = db.Column(db.String(20), nullable=False, default='AST')
    year = db.Column(db.Integer, nullable=False)
    last_number = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    year = db.Column(db.Integer, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    used_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    carryover_amount = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    monthly_budgets = db.relationship('MonthlyBudget', backref='annual_budget', lazy=True)
    carryovers = db.relationship('BudgetCarryover', backref='from_budget', foreign_keys='BudgetCarryover.from_budget_id', lazy=True)

class MonthlyBudget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    annual_budget_id = db.Column(db.Integer, db.ForeignKey('budget.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    year = db.Column(db.Integer, nullable=False)
    month = db.Column(db.Integer, nullable=False)
    quarter = db.Column(db.Integer, nullable=False)
    allocated_amount = db.Column(db.Float, nullable=False, default=0)
    used_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    is_locked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class BudgetCarryover(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    from_budget_id = db.Column(db.Integer, db.ForeignKey('budget.id'))
    from_year = db.Column(db.Integer, nullable=False)
    to_year = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Requisition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    total_amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='draft')
    priority = db.Column(db.String(20), default='normal')
    is_urgent = db.Column(db.Boolean, default=False)
    reason = db.Column(db.Text)
    reject_count = db.Column(db.Integer, default=0)
    reject_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    items = db.relationship('RequisitionItem', backref='requisition', lazy=True, cascade='all, delete-orphan')
    approvals = db.relationship('Approval', backref='requisition', lazy=True)

class RequisitionItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey('requisition.id'))
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    supply_name = db.Column(db.String(200))
    specification = db.Column(db.String(100))
    unit = db.Column(db.String(20))
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    remark = db.Column(db.Text)

class Approval(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey('requisition.id'))
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    step = db.Column(db.Integer, nullable=False)
    step_name = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')
    comment = db.Column(db.Text)
    approved_at = db.Column(db.DateTime)
    batch_id = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class BatchApproval(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    batch_id = db.Column(db.String(50), unique=True, nullable=False)
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    requisition_ids_json = db.Column(db.Text)
    action = db.Column(db.String(20), nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def requisition_ids(self):
        try:
            return json.loads(self.requisition_ids_json) if self.requisition_ids_json else []
        except:
            return []

    @requisition_ids.setter
    def requisition_ids(self, value):
        self.requisition_ids_json = json.dumps(value)

class InRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    requisition_item_id = db.Column(db.Integer, db.ForeignKey('requisition_item.id'))
    batch_no = db.Column(db.String(50))
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    amount = db.Column(db.Float, nullable=False)
    expiry_date = db.Column(db.Date)
    in_date = db.Column(db.DateTime, default=datetime.utcnow)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    remark = db.Column(db.Text)

class Usage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    quantity = db.Column(db.Integer, nullable=False)
    purpose = db.Column(db.String(200))
    status = db.Column(db.String(20), default='in_use')
    return_date = db.Column(db.DateTime)
    due_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    remark = db.Column(db.Text)

class Transfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    from_department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    to_department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='completed')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Repair(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    usage_id = db.Column(db.Integer, db.ForeignKey('usage.id'))
    problem_description = db.Column(db.Text)
    repair_date = db.Column(db.DateTime)
    repair_cost = db.Column(db.Float, default=0)
    repair_result = db.Column(db.String(20))
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))

class Scapping(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    usage_id = db.Column(db.Integer, db.ForeignKey('usage.id'))
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text)
    scapping_date = db.Column(db.DateTime, default=datetime.utcnow)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)

class Stocktaking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    year = db.Column(db.Integer)
    month = db.Column(db.Integer)
    status = db.Column(db.String(20), default='draft')
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    remark = db.Column(db.Text)
    
    items = db.relationship('StocktakingItem', backref='stocktaking', lazy=True, cascade='all, delete-orphan')

class StocktakingItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    stocktaking_id = db.Column(db.Integer, db.ForeignKey('stocktaking.id'))
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    system_quantity = db.Column(db.Integer, nullable=False)
    actual_quantity = db.Column(db.Integer)
    difference = db.Column(db.Integer)
    difference_type = db.Column(db.String(20))
    remark = db.Column(db.Text)
    is_abnormal = db.Column(db.Boolean, default=False)
    suggestion = db.Column(db.Text)

class InspectionRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('supply_category.id'))
    name = db.Column(db.String(200), nullable=False)
    cycle_days = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text)
    check_items = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)

class Inspection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supply_id = db.Column(db.Integer, db.ForeignKey('supply.id'))
    rule_id = db.Column(db.Integer, db.ForeignKey('inspection_rule.id'))
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    inspection_date = db.Column(db.DateTime, default=datetime.utcnow)
    check_result = db.Column(db.Text)
    wear_condition = db.Column(db.String(50))
    maintenance_record = db.Column(db.Text)
    next_inspection_date = db.Column(db.Date)
    remark = db.Column(db.Text)
    is_qualified = db.Column(db.Boolean, default=True)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    message_type = db.Column(db.String(50))
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    related_id = db.Column(db.Integer)
    related_type = db.Column(db.String(50))

class OperationLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    operator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    operation_type = db.Column(db.String(50), nullable=False)
    operation_module = db.Column(db.String(50))
    operation_desc = db.Column(db.String(500))
    target_id = db.Column(db.Integer)
    target_type = db.Column(db.String(50))
    old_value_json = db.Column(db.Text)
    new_value_json = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def old_value(self):
        try:
            return json.loads(self.old_value_json) if self.old_value_json else {}
        except:
            return {}

    @old_value.setter
    def old_value(self, value):
        self.old_value_json = json.dumps(value, ensure_ascii=False)

    @property
    def new_value(self):
        try:
            return json.loads(self.new_value_json) if self.new_value_json else {}
        except:
            return {}

    @new_value.setter
    def new_value(self, value):
        self.new_value_json = json.dumps(value, ensure_ascii=False)

OPERATION_TYPES = {
    'create': '创建',
    'update': '更新',
    'delete': '删除',
    'approve': '审批',
    'reject': '驳回',
    'in_stock': '入库',
    'out_stock': '出库',
    'usage': '领用',
    'return': '归还',
    'transfer': '调拨',
    'repair': '维修',
    'scapping': '报废',
    'stocktaking': '盘点',
    'login': '登录',
    'logout': '登出',
    'export': '导出',
}

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    users = db.relationship('User', backref='role', lazy=True)

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    parent = db.relationship('Department', remote_side=[id], backref='children')
    users = db.relationship('User', backref='department', lazy=True)
    budgets = db.relationship('Budget', backref='department', lazy=True)
    requisitions = db.relationship('Requisition', backref='department', lazy=True)

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    real_name = db.Column(db.String(80))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    requisitions_created = db.relationship('Requisition', backref='creator', foreign_keys='Requisition.creator_id')
    approvals = db.relationship('Approval', backref='approver', lazy=True)
    usages = db.relationship('Usage', backref='user', lazy=True)
    inspections = db.relationship('Inspection', backref='inspector', lazy=True)
    messages = db.relationship('Message', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class SupplyCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('supply_category.id'))
    parent = db.relationship('SupplyCategory', remote_side=[id], backref='children')
    supplies = db.relationship('Supply', backref='category', lazy=True)
    inspection_rules = db.relationship('InspectionRule', backref='category', lazy=True)

class Supply(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(50), unique=True)
    category_id = db.Column(db.Integer, db.ForeignKey('supply_category.id'))
    specification = db.Column(db.String(100))
    unit = db.Column(db.String(20))
    price = db.Column(db.Float, default=0)
    min_stock = db.Column(db.Integer, default=0)
    max_stock = db.Column(db.Integer, default=1000)
    current_stock = db.Column(db.Integer, default=0)
    location = db.Column(db.String(100))
    description = db.Column(db.Text)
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

class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    year = db.Column(db.Integer, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    used_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Requisition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    total_amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='pending')
    priority = db.Column(db.String(20), default='normal')
    reason = db.Column(db.Text)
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
    status = db.Column(db.String(20), default='pending')
    comment = db.Column(db.Text)
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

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
    status = db.Column(db.String(20), default='pending')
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

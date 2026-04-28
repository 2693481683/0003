import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'campus-asset-management-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'asset_management.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    BUDGET_WARNING_THRESHOLD = 0.7
    BUDGET_DANGER_THRESHOLD = 0.9
    
    APPROVAL_STEPS = [
        {'step': 1, 'role': '部门负责人', 'description': '部门负责人审批'},
        {'step': 2, 'role': '行政管理员', 'description': '行政管理员审批'},
    ]

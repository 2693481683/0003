import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from models import db, User, Role, Department, SupplyCategory, Supply, Budget, InspectionRule

def init_database():
    print("正在初始化数据库...")
    
    with app.app_context():
        db.create_all()
        print("数据库表创建完成")
        
        if Role.query.count() == 0:
            print("正在创建角色...")
            roles = [
                Role(name='系统管理员', description='拥有系统最高权限'),
                Role(name='行政管理员', description='管理物资、采购、审批等业务'),
                Role(name='部门负责人', description='审批本部门采购申请'),
                Role(name='普通员工', description='可以申请采购和领用物资')
            ]
            for role in roles:
                db.session.add(role)
            db.session.commit()
            print("角色创建完成")
        
        if Department.query.count() == 0:
            print("正在创建部门...")
            departments = [
                Department(name='校长办公室', code='XZ001'),
                Department(name='教务处', code='XZ002'),
                Department(name='学生处', code='XZ003'),
                Department(name='总务处', code='XZ004'),
                Department(name='财务处', code='XZ005'),
                Department(name='信息技术中心', code='XZ006'),
                Department(name='图书馆', code='XZ007'),
                Department(name='后勤服务中心', code='XZ008')
            ]
            for dept in departments:
                db.session.add(dept)
            db.session.commit()
            print("部门创建完成")
        
        if User.query.count() == 0:
            print("正在创建用户...")
            admin_role = Role.query.filter_by(name='系统管理员').first()
            dept = Department.query.filter_by(code='XZ001').first()
            
            admin = User(
                username='admin',
                real_name='系统管理员',
                email='admin@school.edu',
                phone='13800138000',
                role_id=admin_role.id if admin_role else None,
                department_id=dept.id if dept else None,
                is_active=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            manager_role = Role.query.filter_by(name='行政管理员').first()
            manager = User(
                username='manager',
                real_name='张经理',
                email='manager@school.edu',
                phone='13800138001',
                role_id=manager_role.id if manager_role else None,
                department_id=dept.id if dept else None,
                is_active=True
            )
            manager.set_password('123456')
            db.session.add(manager)
            
            dept_head_role = Role.query.filter_by(name='部门负责人').first()
            dept_head = User(
                username='depthead',
                real_name='李主任',
                email='depthead@school.edu',
                phone='13800138002',
                role_id=dept_head_role.id if dept_head_role else None,
                department_id=dept.id if dept else None,
                is_active=True
            )
            dept_head.set_password('123456')
            db.session.add(dept_head)
            
            user_role = Role.query.filter_by(name='普通员工').first()
            user = User(
                username='user',
                real_name='王老师',
                email='user@school.edu',
                phone='13800138003',
                role_id=user_role.id if user_role else None,
                department_id=dept.id if dept else None,
                is_active=True
            )
            user.set_password('123456')
            db.session.add(user)
            
            db.session.commit()
            print("用户创建完成")
            print("  - admin / admin123 (系统管理员)")
            print("  - manager / 123456 (行政管理员)")
            print("  - depthead / 123456 (部门负责人)")
            print("  - user / 123456 (普通员工)")
        
        if SupplyCategory.query.count() == 0:
            print("正在创建物资分类...")
            categories = [
                SupplyCategory(name='办公设备', code='CAT001', description='办公设备类物资'),
                SupplyCategory(name='办公用品', code='CAT002', description='日常办公用品'),
                SupplyCategory(name='IT设备', code='CAT003', description='信息技术设备'),
                SupplyCategory(name='清洁用品', code='CAT004', description='清洁卫生用品'),
                SupplyCategory(name='耗材', code='CAT005', description='打印耗材等')
            ]
            for cat in categories:
                db.session.add(cat)
            db.session.commit()
            print("物资分类创建完成")
        
        if Supply.query.count() == 0:
            print("正在创建示例物资...")
            cat1 = SupplyCategory.query.filter_by(code='CAT001').first()
            cat2 = SupplyCategory.query.filter_by(code='CAT002').first()
            cat3 = SupplyCategory.query.filter_by(code='CAT003').first()
            cat5 = SupplyCategory.query.filter_by(code='CAT005').first()
            
            supplies = [
                Supply(
                    name='办公桌椅',
                    code='OFF001',
                    category_id=cat1.id if cat1 else None,
                    specification='标准款',
                    unit='套',
                    price=1500.00,
                    min_stock=5,
                    max_stock=50,
                    current_stock=20,
                    location='仓库A区',
                    description='标准办公桌椅套装'
                ),
                Supply(
                    name='文件柜',
                    code='OFF002',
                    category_id=cat1.id if cat1 else None,
                    specification='四门铁质',
                    unit='个',
                    price=800.00,
                    min_stock=3,
                    max_stock=30,
                    current_stock=15,
                    location='仓库A区',
                    description='四门铁皮文件柜'
                ),
                Supply(
                    name='A4打印纸',
                    code='STA001',
                    category_id=cat2.id if cat2 else None,
                    specification='70g 500张/包',
                    unit='包',
                    price=25.00,
                    min_stock=50,
                    max_stock=500,
                    current_stock=300,
                    location='仓库B区',
                    description='优质A4打印纸'
                ),
                Supply(
                    name='中性笔',
                    code='STA002',
                    category_id=cat2.id if cat2 else None,
                    specification='黑色 0.5mm',
                    unit='盒',
                    price=15.00,
                    min_stock=100,
                    max_stock=1000,
                    current_stock=500,
                    location='仓库B区',
                    description='每盒12支'
                ),
                Supply(
                    name='笔记本电脑',
                    code='IT001',
                    category_id=cat3.id if cat3 else None,
                    specification='Lenovo ThinkPad',
                    unit='台',
                    price=5000.00,
                    min_stock=2,
                    max_stock=20,
                    current_stock=8,
                    location='仓库C区',
                    description='商务办公笔记本电脑'
                ),
                Supply(
                    name='打印机墨盒',
                    code='CSM001',
                    category_id=cat5.id if cat5 else None,
                    specification='HP 88A 黑色',
                    unit='个',
                    price=180.00,
                    min_stock=10,
                    max_stock=100,
                    current_stock=45,
                    location='仓库B区',
                    description='适用于HP激光打印机'
                )
            ]
            for supply in supplies:
                db.session.add(supply)
            db.session.commit()
            print("示例物资创建完成")
        
        if Budget.query.count() == 0:
            print("正在创建年度预算...")
            depts = Department.query.all()
            current_year = datetime.now().year
            
            for dept in depts:
                budget = Budget(
                    department_id=dept.id,
                    year=current_year,
                    total_amount=100000.00,
                    used_amount=25000.00,
                    remaining_amount=75000.00
                )
                db.session.add(budget)
            db.session.commit()
            print("年度预算创建完成")
        
        if InspectionRule.query.count() == 0:
            print("正在创建巡检规则...")
            cat1 = SupplyCategory.query.filter_by(code='CAT001').first()
            cat3 = SupplyCategory.query.filter_by(code='CAT003').first()
            
            rules = [
                InspectionRule(
                    category_id=cat1.id if cat1 else None,
                    name='办公设备季度巡检',
                    cycle_days=90,
                    description='办公设备每季度巡检一次',
                    check_items='1. 检查设备外观是否完好\n2. 检查设备功能是否正常\n3. 检查设备清洁情况',
                    is_active=True
                ),
                InspectionRule(
                    category_id=cat3.id if cat3 else None,
                    name='IT设备月度巡检',
                    cycle_days=30,
                    description='IT设备每月巡检一次',
                    check_items='1. 检查系统更新\n2. 检查病毒防护\n3. 检查硬件状态',
                    is_active=True
                )
            ]
            for rule in rules:
                db.session.add(rule)
            db.session.commit()
            print("巡检规则创建完成")
        
        print("\n" + "="*50)
        print("数据库初始化完成！")
        print("="*50)
        print("\n默认账号：")
        print("  用户名: admin, 密码: admin123 (系统管理员)")
        print("  用户名: manager, 密码: 123456 (行政管理员)")
        print("  用户名: depthead, 密码: 123456 (部门负责人)")
        print("  用户名: user, 密码: 123456 (普通员工)")
        print("\n运行 python app.py 启动系统")

if __name__ == '__main__':
    init_database()

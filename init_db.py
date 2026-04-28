import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app
from models import db, User, Role, Department, SupplyCategory, Supply, Budget, MonthlyBudget, InspectionRule, PERMISSIONS_CONFIG, SUPPLY_TYPES

def init_database():
    print("正在初始化数据库...")
    
    with app.app_context():
        db.create_all()
        print("数据库表创建完成")
        
        if Role.query.count() == 0:
            print("正在创建角色...")
            roles_data = [
                ('超级管理员', '拥有系统全部权限，统筹管理所有功能', True),
                ('部门管理员', '负责部门日常管理，初审采购申请', True),
                ('财务审核员', '负责预算审批和财务相关工作', True),
                ('普通教职工', '仅能申请领用物资，无审批权限', True),
            ]
            
            for name, desc, is_system in roles_data:
                role = Role(
                    name=name,
                    description=desc,
                    is_system=is_system,
                    permissions=PERMISSIONS_CONFIG.get(name, {})
                )
                db.session.add(role)
            db.session.commit()
            print("角色创建完成")
            print("  - 超级管理员: 全部权限")
            print("  - 部门管理员: 初审、部门管理")
            print("  - 财务审核员: 预算审批、财务报表")
            print("  - 普通教职工: 申请领用")
        
        if Department.query.count() == 0:
            print("正在创建部门...")
            departments = [
                Department(name='校长办公室', code='XZ001', description='学校行政管理部门'),
                Department(name='教务处', code='XZ002', description='教学管理部门'),
                Department(name='学生处', code='XZ003', description='学生事务管理'),
                Department(name='总务处', code='XZ004', description='后勤保障部门'),
                Department(name='财务处', code='XZ005', description='财务管理部门'),
                Department(name='信息技术中心', code='XZ006', description='信息化建设部门'),
                Department(name='图书馆', code='XZ007', description='图书资料管理'),
                Department(name='后勤服务中心', code='XZ008', description='后勤服务部门')
            ]
            for dept in departments:
                db.session.add(dept)
            db.session.commit()
            print("部门创建完成")
        
        if User.query.count() == 0:
            print("正在创建用户...")
            admin_role = Role.query.filter_by(name='超级管理员').first()
            dept_head_role = Role.query.filter_by(name='部门管理员').first()
            finance_role = Role.query.filter_by(name='财务审核员').first()
            user_role = Role.query.filter_by(name='普通教职工').first()
            
            dept_xz001 = Department.query.filter_by(code='XZ001').first()
            dept_xz004 = Department.query.filter_by(code='XZ004').first()
            dept_xz005 = Department.query.filter_by(code='XZ005').first()
            dept_xz002 = Department.query.filter_by(code='XZ002').first()
            
            admin = User(
                username='admin',
                real_name='系统管理员',
                employee_no='EMP001',
                email='admin@school.edu',
                phone='13800138000',
                role_id=admin_role.id if admin_role else None,
                department_id=dept_xz001.id if dept_xz001 else None,
                is_active=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            dept_admin = User(
                username='deptadmin',
                real_name='李主任',
                employee_no='EMP002',
                email='deptadmin@school.edu',
                phone='13800138001',
                role_id=dept_head_role.id if dept_head_role else None,
                department_id=dept_xz004.id if dept_xz004 else None,
                is_active=True
            )
            dept_admin.set_password('123456')
            db.session.add(dept_admin)
            
            finance = User(
                username='finance',
                real_name='张会计',
                employee_no='EMP003',
                email='finance@school.edu',
                phone='13800138002',
                role_id=finance_role.id if finance_role else None,
                department_id=dept_xz005.id if dept_xz005 else None,
                is_active=True
            )
            finance.set_password('123456')
            db.session.add(finance)
            
            teacher = User(
                username='teacher',
                real_name='王老师',
                employee_no='EMP004',
                email='teacher@school.edu',
                phone='13800138003',
                role_id=user_role.id if user_role else None,
                department_id=dept_xz002.id if dept_xz002 else None,
                is_active=True
            )
            teacher.set_password('123456')
            db.session.add(teacher)
            
            db.session.commit()
            print("用户创建完成")
            print("  - admin / admin123 (超级管理员)")
            print("  - deptadmin / 123456 (部门管理员)")
            print("  - finance / 123456 (财务审核员)")
            print("  - teacher / 123456 (普通教职工)")
        
        if SupplyCategory.query.count() == 0:
            print("正在创建物资分类...")
            categories = [
                {'name': '办公文具', 'code': 'WJ001', 'type': 'stationery', 'min_stock_default': 50, 'description': '各类笔、纸、文件夹等文具用品'},
                {'name': '办公耗材', 'code': 'HC001', 'type': 'consumable', 'min_stock_default': 30, 'description': '墨盒、硒鼓、打印纸等耗材'},
                {'name': '办公设备', 'code': 'SB001', 'type': 'equipment', 'min_stock_default': 5, 'description': '打印机、电脑、复印机等设备'},
                {'name': '办公家具', 'code': 'JJ001', 'type': 'furniture', 'min_stock_default': 3, 'description': '桌椅、文件柜、沙发等家具'},
            ]
            
            for cat_data in categories:
                cat = SupplyCategory(
                    name=cat_data['name'],
                    code=cat_data['code'],
                    type=cat_data['type'],
                    min_stock_default=cat_data['min_stock_default'],
                    description=cat_data['description']
                )
                db.session.add(cat)
            db.session.commit()
            print("物资分类创建完成")
            for type_key, type_info in SUPPLY_TYPES.items():
                print(f"  - {type_info['name']}类别已创建")
        
        if Supply.query.count() == 0:
            print("正在创建示例物资...")
            cat_wj = SupplyCategory.query.filter_by(code='WJ001').first()
            cat_hc = SupplyCategory.query.filter_by(code='HC001').first()
            cat_sb = SupplyCategory.query.filter_by(code='SB001').first()
            cat_jj = SupplyCategory.query.filter_by(code='JJ001').first()
            
            current_year = datetime.now().year
            
            supplies = [
                {
                    'name': '黑色中性笔',
                    'code': 'WJ-B001',
                    'asset_code': f'AST-{current_year}-0001',
                    'category': cat_wj,
                    'specification': '0.5mm 黑色',
                    'unit': '盒',
                    'price': 15.00,
                    'min_stock': 100,
                    'max_stock': 1000,
                    'current_stock': 500,
                    'location': '文具区-A1货架',
                    'description': '晨光品牌，每盒12支'
                },
                {
                    'name': 'A4打印纸',
                    'code': 'HC-P001',
                    'asset_code': f'AST-{current_year}-0002',
                    'category': cat_hc,
                    'specification': '70g 500张/包',
                    'unit': '包',
                    'price': 25.00,
                    'min_stock': 50,
                    'max_stock': 500,
                    'current_stock': 300,
                    'location': '耗材区-B1货架',
                    'description': '优质A4复印打印纸'
                },
                {
                    'name': 'HP打印机墨盒',
                    'code': 'HC-I001',
                    'asset_code': f'AST-{current_year}-0003',
                    'category': cat_hc,
                    'specification': '88A 黑色',
                    'unit': '个',
                    'price': 180.00,
                    'min_stock': 10,
                    'max_stock': 100,
                    'current_stock': 5,
                    'location': '耗材区-B2货架',
                    'description': '适用于HP LaserJet系列打印机'
                },
                {
                    'name': '联想笔记本电脑',
                    'code': 'SB-L001',
                    'asset_code': f'AST-{current_year}-0004',
                    'category': cat_sb,
                    'specification': 'ThinkPad E14',
                    'unit': '台',
                    'price': 4999.00,
                    'min_stock': 2,
                    'max_stock': 20,
                    'current_stock': 8,
                    'location': '设备区-C1货架',
                    'description': '商务办公笔记本，i5处理器',
                    'manufacturer': '联想',
                    'model': 'ThinkPad E14'
                },
                {
                    'name': 'HP激光打印机',
                    'code': 'SB-H001',
                    'asset_code': f'AST-{current_year}-0005',
                    'category': cat_sb,
                    'specification': 'M1136',
                    'unit': '台',
                    'price': 1500.00,
                    'min_stock': 1,
                    'max_stock': 10,
                    'current_stock': 3,
                    'location': '设备区-C2货架',
                    'description': '黑白激光打印一体机',
                    'manufacturer': '惠普',
                    'model': 'LaserJet Pro M1136'
                },
                {
                    'name': '办公桌椅套装',
                    'code': 'JJ-Z001',
                    'asset_code': f'AST-{current_year}-0006',
                    'category': cat_jj,
                    'specification': '标准款',
                    'unit': '套',
                    'price': 1500.00,
                    'min_stock': 5,
                    'max_stock': 50,
                    'current_stock': 20,
                    'location': '家具区-D1区域',
                    'description': '人体工学办公椅+1.2米办公桌'
                },
                {
                    'name': '文件柜',
                    'code': 'JJ-W001',
                    'asset_code': f'AST-{current_year}-0007',
                    'category': cat_jj,
                    'specification': '四门铁质',
                    'unit': '个',
                    'price': 800.00,
                    'min_stock': 3,
                    'max_stock': 30,
                    'current_stock': 15,
                    'location': '家具区-D2区域',
                    'description': '四门铁皮文件柜，带锁'
                },
            ]
            
            for s_data in supplies:
                supply = Supply(
                    name=s_data['name'],
                    code=s_data['code'],
                    asset_code=s_data['asset_code'],
                    category_id=s_data['category'].id if s_data['category'] else None,
                    specification=s_data['specification'],
                    unit=s_data['unit'],
                    price=s_data['price'],
                    min_stock=s_data['min_stock'],
                    max_stock=s_data['max_stock'],
                    current_stock=s_data['current_stock'],
                    location=s_data['location'],
                    description=s_data['description'],
                    manufacturer=s_data.get('manufacturer'),
                    model=s_data.get('model')
                )
                db.session.add(supply)
            
            db.session.commit()
            print("示例物资创建完成")
            print(f"  共创建 {len(supplies)} 种物资，均已分配唯一资产编码")
        
        if Budget.query.count() == 0:
            print("正在创建年度预算...")
            depts = Department.query.all()
            current_year = datetime.now().year
            
            for dept in depts:
                total_budget = 100000.00
                used_amount = 25000.00
                remaining_amount = total_budget - used_amount
                
                budget = Budget(
                    department_id=dept.id,
                    year=current_year,
                    total_amount=total_budget,
                    used_amount=used_amount,
                    remaining_amount=remaining_amount,
                    carryover_amount=0.00
                )
                db.session.add(budget)
                db.session.flush()
                
                monthly_amount = total_budget / 12
                for month in range(1, 13):
                    quarter = (month - 1) // 3 + 1
                    used_monthly = used_amount / 12 if month <= 3 else 0
                    
                    monthly = MonthlyBudget(
                        annual_budget_id=budget.id,
                        department_id=dept.id,
                        year=current_year,
                        month=month,
                        quarter=quarter,
                        allocated_amount=round(monthly_amount, 2),
                        used_amount=round(used_monthly, 2),
                        remaining_amount=round(monthly_amount - used_monthly, 2),
                        is_locked=False
                    )
                    db.session.add(monthly)
            
            db.session.commit()
            print("年度预算创建完成")
            print(f"  已为 {len(depts)} 个部门创建年度预算及月度拆分")
        
        if InspectionRule.query.count() == 0:
            print("正在创建巡检规则...")
            cat_sb = SupplyCategory.query.filter_by(code='SB001').first()
            cat_jj = SupplyCategory.query.filter_by(code='JJ001').first()
            cat_hc = SupplyCategory.query.filter_by(code='HC001').first()
            
            rules = [
                {
                    'category': cat_sb,
                    'name': '办公设备季度巡检',
                    'cycle_days': 90,
                    'description': '办公设备每季度巡检一次',
                    'check_items': '1. 检查设备外观是否完好\n2. 检查设备功能是否正常\n3. 检查设备清洁情况\n4. 检查电源和连接线'
                },
                {
                    'category': cat_jj,
                    'name': '办公家具半年度巡检',
                    'cycle_days': 180,
                    'description': '办公家具每半年巡检一次',
                    'check_items': '1. 检查家具结构是否稳固\n2. 检查五金配件是否松动\n3. 检查表面是否有损坏\n4. 检查摆放位置是否合理'
                },
                {
                    'category': cat_hc,
                    'name': '耗材库存月度检查',
                    'cycle_days': 30,
                    'description': '耗材库存每月检查一次',
                    'check_items': '1. 核对库存数量\n2. 检查是否有过期\n3. 检查包装是否完好\n4. 确认库存警戒线'
                }
            ]
            
            for rule_data in rules:
                rule = InspectionRule(
                    category_id=rule_data['category'].id if rule_data['category'] else None,
                    name=rule_data['name'],
                    cycle_days=rule_data['cycle_days'],
                    description=rule_data['description'],
                    check_items=rule_data['check_items'],
                    is_active=True
                )
                db.session.add(rule)
            
            db.session.commit()
            print("巡检规则创建完成")
        
        print("\n" + "="*60)
        print("数据库初始化完成！")
        print("="*60)
        print("\n【新增四级权限体系】")
        print("  1. 超级管理员 (admin): 全部权限，统筹管理")
        print("  2. 部门管理员 (deptadmin): 初审采购申请、部门管理")
        print("  3. 财务审核员 (finance): 预算审批、财务报表")
        print("  4. 普通教职工 (teacher): 仅能申请领用，无审批权限")
        
        print("\n【物资类型细分】")
        for type_key, type_info in SUPPLY_TYPES.items():
            print(f"  - {type_info['name']}: 独立库存阈值设置")
        
        print("\n【预算管理】")
        print("  - 年度预算 + 月度/季度拆分")
        print("  - 支持预算结转")
        
        print("\n默认登录账号：")
        print("  超级管理员: admin / admin123")
        print("  部门管理员: deptadmin / 123456")
        print("  财务审核员: finance / 123456")
        print("  普通教职工: teacher / 123456")
        print("\n运行 python app.py 启动系统")
        print("="*60)

if __name__ == '__main__':
    init_database()

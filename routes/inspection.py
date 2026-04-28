from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Inspection, InspectionRule, Supply, SupplyCategory, Message
from datetime import datetime, date, timedelta

bp = Blueprint('inspection', __name__, url_prefix='/inspection')

@bp.route('/list')
@login_required
def list():
    inspections = Inspection.query.order_by(Inspection.inspection_date.desc()).all()
    return render_template('inspection/list.html', inspections=inspections)

@bp.route('/rules')
@login_required
def rules():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限查看此页面', 'danger')
        return redirect(url_for('index'))
    
    rules = InspectionRule.query.order_by(InspectionRule.is_active.desc(), InspectionRule.id).all()
    categories = SupplyCategory.query.all()
    
    return render_template('inspection/rules.html', rules=rules, categories=categories)

@bp.route('/rule/create', methods=['GET', 'POST'])
@login_required
def rule_create():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限创建巡检规则', 'danger')
        return redirect(url_for('inspection.rules'))
    
    if request.method == 'POST':
        category_id = request.form.get('category_id', type=int)
        name = request.form.get('name')
        cycle_days = request.form.get('cycle_days', type=int, default=30)
        description = request.form.get('description')
        check_items = request.form.get('check_items')
        
        rule = InspectionRule(
            category_id=category_id or None,
            name=name,
            cycle_days=cycle_days,
            description=description,
            check_items=check_items,
            is_active=True
        )
        db.session.add(rule)
        db.session.commit()
        
        flash('巡检规则创建成功', 'success')
        return redirect(url_for('inspection.rules'))
    
    categories = SupplyCategory.query.all()
    return render_template('inspection/rule_form.html', categories=categories, rule=None)

@bp.route('/rule/<int:rule_id>/edit', methods=['GET', 'POST'])
@login_required
def rule_edit(rule_id):
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限编辑巡检规则', 'danger')
        return redirect(url_for('inspection.rules'))
    
    rule = InspectionRule.query.get_or_404(rule_id)
    
    if request.method == 'POST':
        rule.category_id = request.form.get('category_id', type=int) or None
        rule.name = request.form.get('name')
        rule.cycle_days = request.form.get('cycle_days', type=int, default=30)
        rule.description = request.form.get('description')
        rule.check_items = request.form.get('check_items')
        rule.is_active = request.form.get('is_active') == 'on'
        
        db.session.commit()
        flash('巡检规则更新成功', 'success')
        return redirect(url_for('inspection.rules'))
    
    categories = SupplyCategory.query.all()
    return render_template('inspection/rule_form.html', categories=categories, rule=rule)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        supply_id = request.form.get('supply_id', type=int)
        rule_id = request.form.get('rule_id', type=int)
        check_result = request.form.get('check_result')
        wear_condition = request.form.get('wear_condition')
        maintenance_record = request.form.get('maintenance_record')
        next_inspection_date_str = request.form.get('next_inspection_date')
        remark = request.form.get('remark')
        is_qualified = request.form.get('is_qualified') == 'on'
        
        next_inspection_date = None
        if next_inspection_date_str:
            try:
                next_inspection_date = datetime.strptime(next_inspection_date_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        
        inspection = Inspection(
            supply_id=supply_id,
            rule_id=rule_id or None,
            inspector_id=current_user.id,
            inspection_date=datetime.utcnow(),
            check_result=check_result,
            wear_condition=wear_condition,
            maintenance_record=maintenance_record,
            next_inspection_date=next_inspection_date,
            remark=remark,
            is_qualified=is_qualified
        )
        db.session.add(inspection)
        db.session.commit()
        
        if not is_qualified:
            supply = Supply.query.get(supply_id)
            if supply:
                from models import User, Role
                role = Role.query.filter_by(name='行政管理员').first()
                if role:
                    users = User.query.filter_by(role_id=role.id, is_active=True).all()
                    for user in users:
                        msg = Message(
                            user_id=user.id,
                            title='物资巡检不合格提醒',
                            content=f'物资「{supply.name}」巡检不合格，请及时处理。巡检结果：{check_result}',
                            message_type='inspection',
                            related_id=inspection.id,
                            related_type='inspection'
                        )
                        db.session.add(msg)
                    db.session.commit()
        
        flash('巡检记录创建成功', 'success')
        return redirect(url_for('inspection.list'))
    
    supplies = Supply.query.filter_by(is_active=True).all()
    rules = InspectionRule.query.filter_by(is_active=True).all()
    return render_template('inspection/form.html', supplies=supplies, rules=rules, inspection=None)

@bp.route('/<int:inspection_id>/view')
@login_required
def view(inspection_id):
    inspection = Inspection.query.get_or_404(inspection_id)
    return render_template('inspection/view.html', inspection=inspection)

@bp.route('/upcoming')
@login_required
def upcoming():
    today = date.today()
    next_week = today + timedelta(days=7)
    
    upcoming_inspections = Inspection.query.filter(
        Inspection.next_inspection_date >= today,
        Inspection.next_inspection_date <= next_week
    ).order_by(Inspection.next_inspection_date).all()
    
    overdue_inspections = Inspection.query.filter(
        Inspection.next_inspection_date < today
    ).order_by(Inspection.next_inspection_date).all()
    
    return render_template('inspection/upcoming.html', 
                          upcoming_inspections=upcoming_inspections,
                          overdue_inspections=overdue_inspections,
                          today=today)

@bp.route('/generate_schedule')
@login_required
def generate_schedule():
    if current_user.role and current_user.role.name not in ['系统管理员', '行政管理员']:
        flash('您没有权限生成巡检计划', 'danger')
        return redirect(url_for('inspection.list'))
    
    today = date.today()
    rules = InspectionRule.query.filter_by(is_active=True).all()
    
    created_count = 0
    for rule in rules:
        supplies = []
        if rule.category_id:
            supplies = Supply.query.filter_by(
                category_id=rule.category_id,
                is_active=True
            ).all()
        else:
            supplies = Supply.query.filter_by(is_active=True).all()
        
        for supply in supplies:
            last_inspection = Inspection.query.filter_by(
                supply_id=supply.id
            ).order_by(Inspection.inspection_date.desc()).first()
            
            should_inspect = False
            if not last_inspection:
                should_inspect = True
            else:
                if last_inspection.next_inspection_date and last_inspection.next_inspection_date <= today:
                    should_inspect = True
                elif not last_inspection.next_inspection_date:
                    days_since = (today - last_inspection.inspection_date.date()).days
                    if days_since >= rule.cycle_days:
                        should_inspect = True
            
            if should_inspect:
                existing = Inspection.query.filter(
                    Inspection.supply_id == supply.id,
                    Inspection.is_qualified == None
                ).first()
                
                if not existing:
                    inspection = Inspection(
                        supply_id=supply.id,
                        rule_id=rule.id,
                        inspector_id=current_user.id,
                        inspection_date=datetime.utcnow(),
                        next_inspection_date=today + timedelta(days=rule.cycle_days),
                        is_qualified=True
                    )
                    db.session.add(inspection)
                    created_count += 1
    
    db.session.commit()
    
    if created_count > 0:
        flash(f'已生成 {created_count} 条巡检计划', 'success')
    else:
        flash('暂无需要生成的巡检计划', 'info')
    
    return redirect(url_for('inspection.upcoming'))

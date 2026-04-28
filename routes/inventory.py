from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Supply, Usage, Transfer, Repair, Scapping, InRecord
from datetime import datetime, date

bp = Blueprint('inventory', __name__, url_prefix='/inventory')

@bp.route('/usage/list')
@login_required
def usage_list():
    status = request.args.get('status', '')
    
    query = Usage.query
    
    if status:
        query = query.filter_by(status=status)
    
    usages = query.order_by(Usage.created_at.desc()).all()
    return render_template('inventory/usage_list.html', usages=usages, status=status)

@bp.route('/usage/create', methods=['GET', 'POST'])
@login_required
def usage_create():
    if request.method == 'POST':
        supply_id = request.form.get('supply_id', type=int)
        quantity = request.form.get('quantity', type=int)
        purpose = request.form.get('purpose')
        due_date_str = request.form.get('due_date')
        remark = request.form.get('remark')
        
        supply = Supply.query.get_or_404(supply_id)
        
        if quantity <= 0:
            flash('领用数量必须大于0', 'danger')
            return redirect(url_for('inventory.usage_create'))
        
        if supply.current_stock < quantity:
            flash(f'库存不足，当前库存：{supply.current_stock} {supply.unit}', 'danger')
            return redirect(url_for('inventory.usage_create'))
        
        due_date = None
        if due_date_str:
            try:
                due_date = datetime.strptime(due_date_str, '%Y-%m-%d')
            except ValueError:
                flash('归还日期格式错误', 'danger')
                return redirect(url_for('inventory.usage_create'))
        
        usage = Usage(
            supply_id=supply_id,
            user_id=current_user.id,
            department_id=current_user.department_id,
            quantity=quantity,
            purpose=purpose,
            due_date=due_date,
            remark=remark,
            status='in_use'
        )
        db.session.add(usage)
        
        supply.current_stock -= quantity
        db.session.commit()
        
        flash('领用登记成功', 'success')
        return redirect(url_for('inventory.usage_list'))
    
    supplies = Supply.query.filter(Supply.current_stock > 0, Supply.is_active == True).all()
    return render_template('inventory/usage_form.html', supplies=supplies, usage=None)

@bp.route('/usage/<int:usage_id>/return', methods=['POST'])
@login_required
def usage_return(usage_id):
    usage = Usage.query.get_or_404(usage_id)
    
    if usage.status != 'in_use':
        flash('该领用记录已归还或已作废', 'danger')
        return redirect(url_for('inventory.usage_list'))
    
    usage.status = 'returned'
    usage.return_date = datetime.utcnow()
    
    supply = Supply.query.get(usage.supply_id)
    if supply:
        supply.current_stock += usage.quantity
    
    db.session.commit()
    flash('物资归还成功', 'success')
    return redirect(url_for('inventory.usage_list'))

@bp.route('/transfer/list')
@login_required
def transfer_list():
    transfers = Transfer.query.order_by(Transfer.created_at.desc()).all()
    return render_template('inventory/transfer_list.html', transfers=transfers)

@bp.route('/transfer/create', methods=['GET', 'POST'])
@login_required
def transfer_create():
    if request.method == 'POST':
        supply_id = request.form.get('supply_id', type=int)
        from_department_id = request.form.get('from_department_id', type=int)
        to_department_id = request.form.get('to_department_id', type=int)
        quantity = request.form.get('quantity', type=int)
        reason = request.form.get('reason')
        
        supply = Supply.query.get_or_404(supply_id)
        
        if quantity <= 0:
            flash('调拨数量必须大于0', 'danger')
            return redirect(url_for('inventory.transfer_create'))
        
        if from_department_id == to_department_id:
            flash('调出部门和调入部门不能相同', 'danger')
            return redirect(url_for('inventory.transfer_create'))
        
        transfer = Transfer(
            supply_id=supply_id,
            from_department_id=from_department_id,
            to_department_id=to_department_id,
            quantity=quantity,
            reason=reason,
            operator_id=current_user.id,
            status='completed'
        )
        db.session.add(transfer)
        db.session.commit()
        
        flash('物资调拨成功', 'success')
        return redirect(url_for('inventory.transfer_list'))
    
    supplies = Supply.query.filter(Supply.is_active == True).all()
    from models import Department
    departments = Department.query.all()
    return render_template('inventory/transfer_form.html', supplies=supplies, departments=departments, transfer=None)

@bp.route('/repair/list')
@login_required
def repair_list():
    repairs = Repair.query.order_by(Repair.created_at.desc()).all()
    return render_template('inventory/repair_list.html', repairs=repairs)

@bp.route('/repair/create', methods=['GET', 'POST'])
@login_required
def repair_create():
    if request.method == 'POST':
        supply_id = request.form.get('supply_id', type=int)
        usage_id = request.form.get('usage_id', type=int)
        problem_description = request.form.get('problem_description')
        repair_cost = request.form.get('repair_cost', type=float, default=0)
        repair_result = request.form.get('repair_result')
        remark = request.form.get('remark')
        
        repair = Repair(
            supply_id=supply_id,
            usage_id=usage_id or None,
            problem_description=problem_description,
            repair_date=datetime.utcnow(),
            repair_cost=repair_cost,
            repair_result=repair_result,
            remark=remark,
            operator_id=current_user.id
        )
        db.session.add(repair)
        db.session.commit()
        
        flash('维修记录创建成功', 'success')
        return redirect(url_for('inventory.repair_list'))
    
    supplies = Supply.query.filter(Supply.is_active == True).all()
    usages = Usage.query.filter_by(status='in_use').all()
    return render_template('inventory/repair_form.html', supplies=supplies, usages=usages, repair=None)

@bp.route('/scapping/list')
@login_required
def scapping_list():
    scappings = Scapping.query.order_by(Scapping.scapping_date.desc()).all()
    return render_template('inventory/scapping_list.html', scappings=scappings)

@bp.route('/scapping/create', methods=['GET', 'POST'])
@login_required
def scapping_create():
    if request.method == 'POST':
        supply_id = request.form.get('supply_id', type=int)
        usage_id = request.form.get('usage_id', type=int)
        quantity = request.form.get('quantity', type=int)
        reason = request.form.get('reason')
        
        if quantity <= 0:
            flash('报废数量必须大于0', 'danger')
            return redirect(url_for('inventory.scapping_create'))
        
        scapping = Scapping(
            supply_id=supply_id,
            usage_id=usage_id or None,
            quantity=quantity,
            reason=reason,
            operator_id=current_user.id,
            status='completed'
        )
        db.session.add(scapping)
        db.session.commit()
        
        flash('报废登记成功', 'success')
        return redirect(url_for('inventory.scapping_list'))
    
    supplies = Supply.query.filter(Supply.is_active == True).all()
    usages = Usage.query.filter_by(status='in_use').all()
    return render_template('inventory/scapping_form.html', supplies=supplies, usages=usages, scapping=None)

@bp.route('/in_records')
@login_required
def in_records():
    records = InRecord.query.order_by(InRecord.in_date.desc()).all()
    return render_template('inventory/in_records.html', records=records)

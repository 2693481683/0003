from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from models import db, Stocktaking, StocktakingItem, Supply
from datetime import datetime

bp = Blueprint('stocktaking', __name__, url_prefix='/stocktaking')

@bp.route('/list')
@login_required
def list():
    stocktakings = Stocktaking.query.order_by(Stocktaking.created_at.desc()).all()
    return render_template('stocktaking/list.html', stocktakings=stocktakings)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        title = request.form.get('title')
        year = request.form.get('year', type=int)
        month = request.form.get('month', type=int)
        remark = request.form.get('remark')
        
        stocktaking = Stocktaking(
            title=title,
            year=year,
            month=month,
            status='draft',
            operator_id=current_user.id,
            remark=remark
        )
        db.session.add(stocktaking)
        db.session.commit()
        
        supplies = Supply.query.filter_by(is_active=True).all()
        for supply in supplies:
            item = StocktakingItem(
                stocktaking_id=stocktaking.id,
                supply_id=supply.id,
                system_quantity=supply.current_stock
            )
            db.session.add(item)
        
        db.session.commit()
        flash('盘点单创建成功', 'success')
        return redirect(url_for('stocktaking.edit', stocktaking_id=stocktaking.id))
    
    now = datetime.now()
    return render_template('stocktaking/form.html', stocktaking=None, current_year=now.year, current_month=now.month)

@bp.route('/<int:stocktaking_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(stocktaking_id):
    stocktaking = Stocktaking.query.get_or_404(stocktaking_id)
    
    if stocktaking.status == 'completed':
        flash('该盘点单已完成，无法修改', 'danger')
        return redirect(url_for('stocktaking.view', stocktaking_id=stocktaking.id))
    
    if request.method == 'POST':
        for key, value in request.form.items():
            if key.startswith('actual_'):
                item_id = int(key.replace('actual_', ''))
                actual_quantity = request.form.get(key, type=int)
                remark = request.form.get(f'remark_{item_id}', '')
                
                item = StocktakingItem.query.get(item_id)
                if item:
                    item.actual_quantity = actual_quantity
                    if actual_quantity is not None:
                        item.difference = actual_quantity - item.system_quantity
                        if item.difference != 0:
                            item.is_abnormal = True
                            item.difference_type = 'surplus' if item.difference > 0 else 'shortage'
                            if item.difference > 0:
                                item.suggestion = f'盘盈{abs(item.difference)}，建议核查入库记录并调整库存'
                            else:
                                item.suggestion = f'盘亏{abs(item.difference)}，建议核查领用记录并追究相关责任'
                        else:
                            item.is_abnormal = False
                            item.difference_type = None
                            item.suggestion = '账实相符'
                    item.remark = remark
        
        db.session.commit()
        flash('盘点数据已保存', 'success')
        return redirect(url_for('stocktaking.edit', stocktaking_id=stocktaking.id))
    
    items = StocktakingItem.query.filter_by(stocktaking_id=stocktaking_id).all()
    return render_template('stocktaking/edit.html', stocktaking=stocktaking, items=items)

@bp.route('/<int:stocktaking_id>/submit', methods=['POST'])
@login_required
def submit(stocktaking_id):
    stocktaking = Stocktaking.query.get_or_404(stocktaking_id)
    
    if stocktaking.status == 'completed':
        flash('该盘点单已完成', 'danger')
        return redirect(url_for('stocktaking.list'))
    
    items = StocktakingItem.query.filter_by(stocktaking_id=stocktaking_id).all()
    for item in items:
        if item.actual_quantity is None:
            flash('请完成所有物资的盘点', 'danger')
            return redirect(url_for('stocktaking.edit', stocktaking_id=stocktaking.id))
    
    stocktaking.status = 'completed'
    stocktaking.end_date = datetime.utcnow()
    db.session.commit()
    
    flash('盘点单已提交完成', 'success')
    return redirect(url_for('stocktaking.view', stocktaking_id=stocktaking.id))

@bp.route('/<int:stocktaking_id>/view')
@login_required
def view(stocktaking_id):
    stocktaking = Stocktaking.query.get_or_404(stocktaking_id)
    items = StocktakingItem.query.filter_by(stocktaking_id=stocktaking_id).all()
    
    abnormal_items = [item for item in items if item.is_abnormal]
    normal_items = [item for item in items if not item.is_abnormal]
    
    total_supplies = len(items)
    abnormal_count = len(abnormal_items)
    normal_count = len(normal_items)
    
    total_difference = sum(item.difference or 0 for item in abnormal_items)
    
    return render_template('stocktaking/view.html', 
                          stocktaking=stocktaking, 
                          items=items,
                          abnormal_items=abnormal_items,
                          normal_items=normal_items,
                          total_supplies=total_supplies,
                          abnormal_count=abnormal_count,
                          normal_count=normal_count,
                          total_difference=total_difference)

@bp.route('/<int:stocktaking_id>/report')
@login_required
def report(stocktaking_id):
    stocktaking = Stocktaking.query.get_or_404(stocktaking_id)
    items = StocktakingItem.query.filter_by(stocktaking_id=stocktaking_id).all()
    
    abnormal_items = [item for item in items if item.is_abnormal]
    
    surplus_count = sum(1 for item in abnormal_items if item.difference_type == 'surplus')
    shortage_count = sum(1 for item in abnormal_items if item.difference_type == 'shortage')
    
    return render_template('stocktaking/report.html', 
                          stocktaking=stocktaking, 
                          items=items,
                          abnormal_items=abnormal_items,
                          surplus_count=surplus_count,
                          shortage_count=shortage_count)

from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from models import db, Supply, SupplyCategory, InRecord
from datetime import datetime

bp = Blueprint('supply', __name__, url_prefix='/supply')

@bp.route('/list')
@login_required
def list():
    category_id = request.args.get('category_id', type=int)
    keyword = request.args.get('keyword', '')
    
    query = Supply.query.filter_by(is_active=True)
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    if keyword:
        query = query.filter(
            db.or_(
                Supply.name.contains(keyword),
                Supply.code.contains(keyword),
                Supply.specification.contains(keyword)
            )
        )
    
    supplies = query.order_by(Supply.created_at.desc()).all()
    categories = SupplyCategory.query.all()
    
    return render_template('supply/list.html', supplies=supplies, categories=categories, 
                          category_id=category_id, keyword=keyword)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        name = request.form.get('name')
        code = request.form.get('code')
        category_id = request.form.get('category_id')
        specification = request.form.get('specification')
        unit = request.form.get('unit')
        price = request.form.get('price', type=float, default=0)
        min_stock = request.form.get('min_stock', type=int, default=0)
        max_stock = request.form.get('max_stock', type=int, default=1000)
        location = request.form.get('location')
        description = request.form.get('description')
        
        if Supply.query.filter_by(code=code).first():
            flash('物资编码已存在', 'danger')
            return redirect(url_for('supply.create'))
        
        supply = Supply(
            name=name,
            code=code,
            category_id=category_id or None,
            specification=specification,
            unit=unit,
            price=price,
            min_stock=min_stock,
            max_stock=max_stock,
            location=location,
            description=description
        )
        db.session.add(supply)
        db.session.commit()
        flash('物资创建成功', 'success')
        return redirect(url_for('supply.list'))
    
    categories = SupplyCategory.query.all()
    return render_template('supply/form.html', categories=categories, supply=None)

@bp.route('/<int:supply_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(supply_id):
    supply = Supply.query.get_or_404(supply_id)
    
    if request.method == 'POST':
        supply.name = request.form.get('name')
        supply.category_id = request.form.get('category_id') or None
        supply.specification = request.form.get('specification')
        supply.unit = request.form.get('unit')
        supply.price = request.form.get('price', type=float, default=0)
        supply.min_stock = request.form.get('min_stock', type=int, default=0)
        supply.max_stock = request.form.get('max_stock', type=int, default=1000)
        supply.location = request.form.get('location')
        supply.description = request.form.get('description')
        
        db.session.commit()
        flash('物资信息更新成功', 'success')
        return redirect(url_for('supply.list'))
    
    categories = SupplyCategory.query.all()
    return render_template('supply/form.html', categories=categories, supply=supply)

@bp.route('/<int:supply_id>/view')
@login_required
def view(supply_id):
    supply = Supply.query.get_or_404(supply_id)
    in_records = InRecord.query.filter_by(supply_id=supply_id).order_by(InRecord.in_date.desc()).limit(20).all()
    return render_template('supply/view.html', supply=supply, in_records=in_records)

@bp.route('/<int:supply_id>/in', methods=['GET', 'POST'])
@login_required
def in_stock(supply_id):
    supply = Supply.query.get_or_404(supply_id)
    
    if request.method == 'POST':
        quantity = request.form.get('quantity', type=int)
        price = request.form.get('price', type=float, default=supply.price)
        batch_no = request.form.get('batch_no')
        remark = request.form.get('remark')
        
        if quantity <= 0:
            flash('入库数量必须大于0', 'danger')
            return redirect(url_for('supply.in_stock', supply_id=supply_id))
        
        in_record = InRecord(
            supply_id=supply_id,
            batch_no=batch_no,
            quantity=quantity,
            price=price,
            amount=quantity * price,
            operator_id=current_user.id,
            remark=remark
        )
        db.session.add(in_record)
        
        supply.current_stock += quantity
        db.session.commit()
        
        flash(f'入库成功，新增库存 {quantity} {supply.unit}', 'success')
        return redirect(url_for('supply.view', supply_id=supply_id))
    
    return render_template('supply/in_form.html', supply=supply)

@bp.route('/categories')
@login_required
def categories():
    categories = SupplyCategory.query.order_by(SupplyCategory.code).all()
    return render_template('supply/categories.html', categories=categories)

@bp.route('/category/create', methods=['GET', 'POST'])
@login_required
def category_create():
    if request.method == 'POST':
        name = request.form.get('name')
        code = request.form.get('code')
        description = request.form.get('description')
        parent_id = request.form.get('parent_id')
        
        if SupplyCategory.query.filter_by(code=code).first():
            flash('分类编码已存在', 'danger')
            return redirect(url_for('supply.category_create'))
        
        category = SupplyCategory(
            name=name,
            code=code,
            description=description,
            parent_id=parent_id or None
        )
        db.session.add(category)
        db.session.commit()
        flash('分类创建成功', 'success')
        return redirect(url_for('supply.categories'))
    
    categories = SupplyCategory.query.all()
    return render_template('supply/category_form.html', categories=categories, category=None)

@bp.route('/category/<int:cat_id>/edit', methods=['GET', 'POST'])
@login_required
def category_edit(cat_id):
    category = SupplyCategory.query.get_or_404(cat_id)
    
    if request.method == 'POST':
        category.name = request.form.get('name')
        category.code = request.form.get('code')
        category.description = request.form.get('description')
        category.parent_id = request.form.get('parent_id') or None
        
        db.session.commit()
        flash('分类信息更新成功', 'success')
        return redirect(url_for('supply.categories'))
    
    categories = SupplyCategory.query.filter(SupplyCategory.id != cat_id).all()
    return render_template('supply/category_form.html', categories=categories, category=category)

@bp.route('/low_stock')
@login_required
def low_stock():
    supplies = Supply.query.filter(
        Supply.current_stock <= Supply.min_stock,
        Supply.is_active == True
    ).order_by(Supply.current_stock.asc()).all()
    
    return render_template('supply/low_stock.html', supplies=supplies)

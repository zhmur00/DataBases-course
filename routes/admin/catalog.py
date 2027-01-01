from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db
from sqlalchemy import text
from . import admin_required
from db_api import get_db_connection

catalog_bp = Blueprint('catalog', __name__, url_prefix='/catalog')

@catalog_bp.route('/')
@admin_required
def index():
    query = text("""
        SELECT model, product_type, brand, price, stock_qty, guarantee, is_active
        FROM sa8_product
        ORDER BY is_active DESC, brand, model
    """)
    products = db.session.execute(query).fetchall()
    return render_template('admin/catalog.html', products=products)

@catalog_bp.route('/add', methods=['POST'])
@admin_required
def add_product():
    model = request.form.get('model', '').strip()
    product_type = request.form.get('product_type', '').strip()
    brand = request.form.get('brand', '').strip()
    price = request.form.get('price', type=float)
    stock_qty = request.form.get('stock_qty', type=int)
    guarantee = request.form.get('guarantee', type=int)
    admin_phone = session.get('admin_phone')

    # Проверка на отрицательные значения и нули
    if price is None or price <= 0:
        flash('Цена должна быть больше нуля', 'danger')
        return redirect(url_for('admin.catalog.index'))
        
    if stock_qty is None or stock_qty < 0:
        flash('Количество на складе не может быть отрицательным', 'danger')
        return redirect(url_for('admin.catalog.index'))

    try:
        db.session.execute(
            text("""
                CALL sa8_add_product(
                    CAST(:model AS VARCHAR), 
                    CAST(:type AS VARCHAR), 
                    CAST(:brand AS VARCHAR), 
                    CAST(:price AS NUMERIC), 
                    CAST(:admin AS VARCHAR), 
                    CAST(:stock AS INTEGER), 
                    CAST(:guarantee AS SMALLINT)
                )
            """),
            {
                'model': model, 
                'type': product_type, 
                'brand': brand,
                'price': price, 
                'admin': admin_phone, 
                'stock': stock_qty, 
                'guarantee': guarantee
            }
        )
        db.session.commit()
        flash('Товар успешно добавлен', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при добавлении: {e}', 'danger')

    return redirect(url_for('admin.catalog.index'))

@catalog_bp.route('/update/<model>', methods=['POST'])
@admin_required
def update_product(model):
    price = request.form.get('price', type=float)
    stock_qty = request.form.get('stock_qty', type=int)
    guarantee = request.form.get('guarantee', type=int)
    admin_phone = session.get('admin_phone')

    # Проверка на отрицательные значения и нули
    if price is None or price <= 0:
        flash('Цена должна быть больше нуля', 'danger')
        return redirect(url_for('admin.catalog.index'))
        
    if stock_qty is None or stock_qty < 0:
        flash('Количество на складе не может быть отрицательным', 'danger')
        return redirect(url_for('admin.catalog.index'))

    try:
        db.session.execute(
            text("""
                CALL sa8_update_product(
                    CAST(:model AS VARCHAR), 
                    NULL, 
                    NULL, 
                    CAST(:price AS NUMERIC), 
                    CAST(:stock AS INTEGER), 
                    CAST(:guarantee AS SMALLINT), 
                    CAST(:admin AS VARCHAR), 
                    NULL
                )
            """),
            {
                'model': model, 
                'price': price, 
                'stock': stock_qty, 
                'guarantee': guarantee, 
                'admin': admin_phone
            }
        )
        db.session.commit()
        flash('Данные товара обновлены', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при обновлении: {e}', 'danger')

    return redirect(url_for('admin.catalog.index'))

@catalog_bp.route('/<model>/toggle', methods=['POST'])
def toggle_product(model):
    if session.get('role') != 'admin':
        flash('доступ запрещён', 'danger')
        return redirect(url_for('auth.login'))

    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "call sa8_toggle_product_status(%s)",
            (model,)
        )
        conn.commit()
        flash(f'статус товара {model} изменён', 'success')
    except Exception as e:
        if conn:
            conn.rollback()
        flash(f'ошибка при изменении статуса: {e}', 'danger')
    finally:
        if conn:
            conn.close()

    return redirect(url_for('admin.catalog.index'))
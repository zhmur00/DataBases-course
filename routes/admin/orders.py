from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db
from sqlalchemy import text
from . import admin_required

orders_bp = Blueprint('orders', __name__, url_prefix='/orders')

@orders_bp.route('/')
@admin_required
def index():
    status_filter = request.args.get('status', 'all')
    
    base_query = """
        SELECT o.*,
            (
                SELECT COUNT(*)
                FROM sa8_order_item oi
                WHERE oi.order_num = o.order_num
                  AND fn_get_warranty_end_date(o.order_num, oi.model) < CURRENT_DATE
            ) AS expired_items_count
        FROM v_admin_orders o
    """
    
    if status_filter != 'all':
        query = text(base_query + " WHERE o.status = :status ORDER BY o.order_date DESC")
        res = db.session.execute(query, {'status': status_filter}).fetchall()
    else:
        query = text(base_query + " ORDER BY o.order_date DESC")
        res = db.session.execute(query).fetchall()

    orders_list = []
    for row in res:
        order_dict = dict(row._mapping)
        order_dict['can_refund'] = (order_dict['expired_items_count'] == 0)
        orders_list.append(order_dict)
        
    return render_template('admin/orders.html', orders=orders_list, current_status=status_filter)

@orders_bp.route('/<int:order_num>/status', methods=['POST'])
@admin_required
def update_order_status(order_num):
    new_status = request.form.get('status')
    admin_phone = session.get('admin_phone')
    
    if not new_status:
        flash('выберите новый статус', 'warning')
        return redirect(url_for('admin.orders.index'))

    try:
        current_status = db.session.execute(
            text("SELECT status FROM sa8_order WHERE order_num = :num"), 
            {'num': order_num}
        ).scalar()

        if current_status == 'done' and new_status == 'cancelled':
            expired_check = db.session.execute(
                text("""
                    SELECT COUNT(*)
                    FROM sa8_order_item oi
                    WHERE oi.order_num = :num
                      AND fn_get_warranty_end_date(:num, oi.model) < CURRENT_DATE
                """),
                {'num': order_num}
            ).scalar()
            
            if expired_check > 0:
                flash('невозможно оформить возврат: гарантийный срок на некоторые товары истек', 'danger')
                return redirect(url_for('admin.orders.index'))

        is_paid_flag = True if new_status == 'paid' else None

        db.session.execute(
            text("CALL sa8_update_order_status(:num, CAST(:status AS VARCHAR), :is_paid, CAST(:admin AS VARCHAR))"),
            {
                'num': order_num, 
                'status': new_status, 
                'is_paid': is_paid_flag,
                'admin': admin_phone
            }
        )
        db.session.commit()
        flash(f'статус заказа #{order_num} обновлен', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'ошибка: {e}', 'danger')

    return redirect(url_for('admin.orders.index'))

@orders_bp.route('/<int:order_num>/ship', methods=['POST'])
@admin_required
def ship_order(order_num):
    admin_phone = session.get('admin_phone')
    try:
        db.session.execute(
            text("""
                CALL sa8_ship_order(
                    CAST(:num AS INTEGER), 
                    CAST(:admin AS VARCHAR)
                )
            """),
            {'num': order_num, 'admin': admin_phone}
        )
        db.session.commit()
        flash(f'заказ #{order_num} отгружен со склада', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'ошибка отгрузки: {e}', 'danger')
    return redirect(url_for('admin.orders.index'))

@orders_bp.route('/<int:order_num>/items')
@admin_required
def order_items(order_num):
    order = db.session.execute(
        text("SELECT * FROM sa8_order WHERE order_num = :num"), 
        {'num': order_num}
    ).fetchone()
    
    if not order:
        flash('заказ не найден', 'danger')
        return redirect(url_for('admin.orders.index'))

    items = db.session.execute(
        text("""
            SELECT oi.order_item_id, oi.model, oi.quantity, oi.unit_price, 
                   (oi.quantity * oi.unit_price) AS total_price,
                   pr.product_type, pr.brand
            FROM sa8_order_item oi
            JOIN sa8_product pr ON oi.model = pr.model
            WHERE oi.order_num = :num
            ORDER BY oi.order_item_id
        """), 
        {'num': order_num}
    ).fetchall()

    available_products = db.session.execute(
        text("""
            SELECT model, brand, product_type, price, stock_qty 
            FROM sa8_product 
            WHERE is_active = TRUE AND stock_qty > 0
            ORDER BY brand, model
        """)
    ).fetchall()

    return render_template('admin/order_items.html', order=order, items=items, available_products=available_products)

@orders_bp.route('/<int:order_num>/items/delete/<int:item_id>', methods=['POST'])
@admin_required
def delete_order_item(order_num, item_id):
    try:
        items_count = db.session.execute(
            text("SELECT COUNT(*) FROM sa8_order_item WHERE order_num = :num"),
            {'num': order_num}
        ).scalar()

        if items_count <= 1:
            flash('нельзя удалить последнюю позицию из заказа. если клиент передумал, отмените весь заказ.', 'warning')
            return redirect(url_for('admin.orders.order_items', order_num=order_num))

        model = db.session.execute(
            text("SELECT model FROM sa8_order_item WHERE order_item_id = :id"),
            {'id': item_id}
        ).scalar()

        if model:
            db.session.execute(
                text("CALL sa8_delete_order_item(:num, CAST(:model AS VARCHAR))"),
                {'num': order_num, 'model': model}
            )
            db.session.commit()
            flash('позиция удалена, сумма заказа пересчитана', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'ошибка при удалении: {e}', 'danger')
    
    return redirect(url_for('admin.orders.order_items', order_num=order_num))

@orders_bp.route('/<int:order_num>/items/add', methods=['POST'])
@admin_required
def add_order_item(order_num):
    model = request.form.get('model')
    quantity = request.form.get('quantity', type=int)

    if not model or not quantity or quantity <= 0:
        flash('неверное количество товара', 'danger')
        return redirect(url_for('admin.orders.order_items', order_num=order_num))

    try:
        product = db.session.execute(
            text("SELECT price, stock_qty FROM sa8_product WHERE model = :model AND is_active = TRUE"),
            {'model': model}
        ).fetchone()

        if not product:
            flash('товар не найден или снят с продажи', 'danger')
            return redirect(url_for('admin.orders.order_items', order_num=order_num))

        existing_item = db.session.execute(
            text("SELECT quantity FROM sa8_order_item WHERE order_num = :num AND model = :model"),
            {'num': order_num, 'model': model}
        ).fetchone()

        current_in_order = existing_item.quantity if existing_item else 0
        total_needed = current_in_order + quantity

        if total_needed > product.stock_qty:
            flash(f'на складе недостаточно товара {model}. (в заказе уже: {current_in_order}, на складе: {product.stock_qty})', 'danger')
            return redirect(url_for('admin.orders.order_items', order_num=order_num))

        if existing_item:
            db.session.execute(
                text("""
                    CALL sa8_update_order_item(
                        :num, 
                        CAST(:model AS VARCHAR(50)), 
                        CAST(:qty AS SMALLINT), 
                        NULL
                    )
                """),
                {'num': order_num, 'model': model, 'qty': total_needed}
            )
            flash('количество товара в заказе увеличено, сумма пересчитана', 'success')
        else:
            db.session.execute(
                text("""
                    CALL sa8_add_order_item(
                        :num, 
                        CAST(:model AS VARCHAR(50)), 
                        CAST(:qty AS SMALLINT), 
                        CAST(:price AS NUMERIC(12,2))
                    )
                """),
                {'num': order_num, 'model': model, 'qty': quantity, 'price': product.price}
            )
            flash('позиция добавлена, сумма заказа пересчитана', 'success')

        db.session.commit()

    except Exception as e:
        db.session.rollback()
        flash(f'ошибка при добавлении: {e}', 'danger')

    return redirect(url_for('admin.orders.order_items', order_num=order_num))

@orders_bp.route('/<int:order_num>/items/update/<int:item_id>', methods=['POST'])
@admin_required
def update_item_quantity(order_num, item_id):
    new_quantity = request.form.get('quantity', type=int)

    if not new_quantity or new_quantity <= 0:
        flash('неверное количество', 'danger')
        return redirect(url_for('admin.orders.order_items', order_num=order_num))

    try:
        model = db.session.execute(
            text("SELECT model FROM sa8_order_item WHERE order_item_id = :id"),
            {'id': item_id}
        ).scalar()

        if not model:
            flash('позиция не найдена', 'danger')
            return redirect(url_for('admin.orders.order_items', order_num=order_num))

        product = db.session.execute(
            text("SELECT stock_qty FROM sa8_product WHERE model = :model"),
            {'model': model}
        ).fetchone()

        if new_quantity > product.stock_qty:
            flash(f'на складе недостаточно товара (доступно: {product.stock_qty})', 'danger')
            return redirect(url_for('admin.orders.order_items', order_num=order_num))

        db.session.execute(
            text("CALL sa8_update_order_item(:num, CAST(:model AS VARCHAR(50)), CAST(:qty AS SMALLINT), NULL)"),
            {'num': order_num, 'model': model, 'qty': new_quantity}
        )
        db.session.commit()
        flash('количество обновлено, сумма пересчитана', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'ошибка обновления: {e}', 'danger')

    return redirect(url_for('admin.orders.order_items', order_num=order_num))
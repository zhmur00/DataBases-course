from flask import Blueprint, render_template, session, redirect, url_for, flash, request
from models import db
from sqlalchemy import text
from datetime import datetime
import json

profile_bp = Blueprint('profile', __name__)

@profile_bp.route('/profile')
def profile():
    if 'user_id' not in session:
        flash('войдите, чтобы просмотреть профиль', 'warning')
        return redirect(url_for('auth.login'))

    if session.get('role') != 'client':
        flash('эта страница доступна только клиентам', 'warning')
        return redirect(url_for('index'))

    client_phone = session.get('client_phone')
    
    if client_phone:
        check_client = db.session.execute(
            text("SELECT 1 FROM sa8_client WHERE client_phone = :p"),
            {'p': client_phone}
        ).fetchone()
        
        if not check_client:
            session.clear()
            flash('Ваш аккаунт был удален администратором', 'danger')
            return redirect(url_for('auth.login'))

    cart = session.get('cart', {})
    
    out_of_stock = []
    for model, item in list(cart.items()):
        res = db.session.execute(
            text("SELECT stock_qty FROM sa8_product WHERE model = :m"),
            {'m': model}
        ).fetchone()
        
        stock = res.stock_qty if res else 0
        
        if item['quantity'] > stock:
            out_of_stock.append(f"{model} (доступно: {stock}, в корзине: {item['quantity']})")
            if stock == 0:
                del cart[model]
            else:
                cart[model]['quantity'] = stock
                
    if out_of_stock:
        flash(f'Внимание! Количество некоторых товаров было изменено из-за нехватки на складе: {", ".join(out_of_stock)}', 'warning')
        session['cart'] = cart
        session.modified = True
    
    base_total = sum(item['price'] * item['quantity'] for item in cart.values())
    
    client_bd = None
    client_address = None
    client_fio = ""
    
    if client_phone:
        row = db.session.execute(
            text("SELECT client_bd, client_address, client_fio FROM sa8_client WHERE client_phone = :p"),
            {'p': client_phone}
        ).fetchone()
        if row:
            client_bd = row.client_bd
            client_address = row.client_address
            client_fio = row.client_fio

    final_total = base_total
    discount_applied = False

    if base_total > 0:
        res = db.session.execute(
            text("""
                SELECT fn_calc_final_price_python(
                    :order_date, 
                    :client_bd, 
                    :base_sum
                ) AS final_price
            """),
            {
                'order_date': datetime.now(),
                'client_bd': client_bd,
                'base_sum': base_total
            }
        ).fetchone()
        
        if res and res.final_price is not None:
            final_total = float(res.final_price)
            if final_total < base_total:
                discount_applied = True

    return render_template(
        'profile.html', 
        cart=cart, 
        base_total=base_total, 
        final_total=final_total, 
        discount_applied=discount_applied,
        client_address=client_address,
        client_fio=client_fio
    )

@profile_bp.route('/profile/clear-cart', methods=['POST'])
def clear_cart():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    session.pop('cart', None)
    flash('корзина очищена', 'info')
    return redirect(url_for('profile.profile'))

@profile_bp.route('/profile/checkout', methods=['POST'])
def checkout():
    if 'user_id' not in session or session.get('role') != 'client':
        flash('оформлять заказы могут только клиенты', 'warning')
        return redirect(url_for('auth.login'))

    cart = session.get('cart', {})
    if not cart:
        flash('корзина пуста', 'warning')
        return redirect(url_for('profile.profile'))

    is_delivery = request.form.get('is_delivery') == '1'
    client_phone = session.get('client_phone')

    items_json = [{"model": model, "quantity": item['quantity']} for model, item in cart.items()]

    try:
        db.session.execute(
            text("""
                CALL sa8_place_order(
                    :phone, 
                    CAST(:items AS jsonb), 
                    NULL, 
                    :delivery, 
                    NULL
                )
            """),
            {
                'phone': client_phone,
                'items': json.dumps(items_json),
                'delivery': is_delivery
            }
        )
        db.session.commit()
        
        session.pop('cart', None)
        flash('заказ успешно оформлен!', 'success')
        return redirect(url_for('catalog.catalog'))

    except Exception as e:
        db.session.rollback()
        error_msg = str(e)
        if "Недостаточно товара" in error_msg or "снят с производства" in error_msg:
            flash(f'Ошибка при оформлении: {error_msg}', 'danger')
        else:
            flash('Произошла ошибка при оформлении заказа. Попробуйте позже.', 'danger')
        return redirect(url_for('profile.profile'))

@profile_bp.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session or session.get('role') != 'client':
        flash('доступ запрещен', 'warning')
        return redirect(url_for('auth.login'))

    client_phone = session.get('client_phone')
    if not client_phone:
        flash('ошибка: телефон клиента не найден', 'danger')
        return redirect(url_for('profile.profile'))

    if request.method == 'POST':
        fio = request.form.get('fio', '').strip()
        bd = request.form.get('bd') or None
        address = request.form.get('address', '').strip() or None

        try:
            db.session.execute(
                text("CALL sa8_update_client(:phone, :fio, null, :bd, :address)"),
                {
                    'phone': client_phone, 
                    'fio': fio,
                    'bd': bd, 
                    'address': address
                }
            )
            db.session.commit()
            flash('данные успешно обновлены', 'success')
            return redirect(url_for('profile.profile'))
        except Exception as e:
            db.session.rollback()
            flash(f'ошибка при обновлении: {e}', 'danger')

    row = db.session.execute(
        text("SELECT client_fio, client_bd, client_address FROM sa8_client WHERE client_phone = :p"),
        {'p': client_phone}
    ).fetchone()

    client = {
        'fio': row.client_fio if row else '',
        'bd': row.client_bd.strftime('%Y-%m-%d') if row and row.client_bd else '',
        'address': row.client_address if row and row.client_address else ''
    }

    return render_template('edit_profile.html', client=client)

@profile_bp.route('/profile/cart/update/<model>', methods=['POST'])
def update_cart_quantity(model):
    if 'user_id' not in session or session.get('role') != 'client':
        return redirect(url_for('auth.login'))

    action = request.form.get('action') # 'plus' или 'minus'
    cart = session.get('cart', {})

    if model in cart:
        # Получаем актуальный остаток на складе
        res = db.session.execute(
            text("SELECT stock_qty FROM sa8_product WHERE model = :m"),
            {'m': model}
        ).fetchone()
        stock = res.stock_qty if res else 0

        if action == 'plus':
            if cart[model]['quantity'] < stock:
                cart[model]['quantity'] += 1
            else:
                flash(f'На складе больше нет товара {model}', 'warning')
        elif action == 'minus':
            if cart[model]['quantity'] > 1:
                cart[model]['quantity'] -= 1
            else:
                del cart[model] # Если нажали минус на "1", удаляем товар

        session['cart'] = cart
        session.modified = True

    return redirect(url_for('profile.profile'))


@profile_bp.route('/profile/cart/remove/<model>', methods=['POST'])
def remove_from_cart(model):
    if 'user_id' not in session or session.get('role') != 'client':
        return redirect(url_for('auth.login'))

    cart = session.get('cart', {})
    if model in cart:
        del cart[model]
        session['cart'] = cart
        session.modified = True
        flash(f'Товар {model} удален из корзины', 'info')

    return redirect(url_for('profile.profile'))

@profile_bp.route('/profile/orders')
def my_orders():
    if 'user_id' not in session or session.get('role') != 'client':
        flash('доступ запрещен', 'warning')
        return redirect(url_for('auth.login'))

    client_phone = session.get('client_phone')
    
    # Получаем историю заказов клиента
    query = text("""
        SELECT o.order_num, o.order_date, o.status, o.total_sum, o.is_delivery,
               COUNT(oi.order_item_id) as items_count
        FROM sa8_order o
        LEFT JOIN sa8_order_item oi ON o.order_num = oi.order_num
        WHERE o.client_phone = :phone
        GROUP BY o.order_num, o.order_date, o.status, o.total_sum, o.is_delivery
        ORDER BY o.order_date DESC
    """)
    
    orders = db.session.execute(query, {'phone': client_phone}).fetchall()
    
    return render_template('my_orders.html', orders=orders)
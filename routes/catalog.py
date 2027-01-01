from flask import Blueprint, render_template, session, redirect, url_for, flash
from models import db
from sqlalchemy import text

catalog_bp = Blueprint('catalog', __name__)

@catalog_bp.route('/catalog')
def catalog():
    if session.get('role') == 'client' and session.get('client_phone'):
        check = db.session.execute(
            text("SELECT 1 FROM sa8_client WHERE client_phone = :p"),
            {'p': session.get('client_phone')}
        ).fetchone()
        if not check:
            session.clear()
            flash('Ваш аккаунт был удален', 'warning')
            return redirect(url_for('auth.login'))

    sql = text("""
        SELECT c.model,
               c.product_type,
               c.brand,
               c.price,
               c.guarantee,
               p.stock_qty
        FROM v_client_catalog c
        JOIN sa8_product p ON p.model = c.model
        ORDER BY c.brand, c.model
    """)

    rows = db.session.execute(sql).fetchall()

    products = [{
        'model': r.model,
        'product_type': r.product_type,
        'brand': r.brand,
        'price': r.price,
        'guarantee': r.guarantee,
        'in_stock': (r.stock_qty or 0) > 0,
    } for r in rows]

    return render_template('catalog.html', products=products)

@catalog_bp.route('/cart/add/<model>', methods=['POST'])
def add_to_cart(model):
    if 'user_id' not in session:
        flash('чтобы добавить товар в корзину, войдите в аккаунт', 'warning')
        return redirect(url_for('auth.login'))

    if session.get('role') != 'client':
        flash('добавлять товары в корзину могут только клиенты', 'warning')
        return redirect(url_for('catalog.catalog'))

    sql = text("SELECT price, stock_qty FROM sa8_product WHERE model = :m AND is_active = TRUE")
    row = db.session.execute(sql, {'m': model}).fetchone()
    
    if not row:
        flash('товар не найден или снят с продажи', 'danger')
        return redirect(url_for('catalog.catalog'))

    max_qty = row.stock_qty
    
    cart = session.get('cart', {})
    current_qty = cart.get(model, {}).get('quantity', 0)
    
    if current_qty >= max_qty:
        flash(f'На складе всего {max_qty} шт. товара {model}. Больше добавить нельзя.', 'warning')
        return redirect(url_for('catalog.catalog'))

    if model in cart:
        cart[model]['quantity'] += 1
    else:
        cart[model] = {
            'model': model,
            'price': float(row.price),
            'quantity': 1
        }
    
    session['cart'] = cart
    session.modified = True
    
    flash(f'товар {model} добавлен в корзину', 'success')
    return redirect(url_for('catalog.catalog'))
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models import db, AppUser
from sqlalchemy import text
from . import admin_required

clients_bp = Blueprint('clients', __name__, url_prefix='/clients')

@clients_bp.route('/')
@admin_required
def index():
    query = text("""
        SELECT c.client_phone, c.client_fio, c.client_bd, c.client_address, a.login
        FROM sa8_client c
        LEFT JOIN app_users a ON c.client_phone = a.client_phone
        WHERE c.client_phone != '+70000000000'
        ORDER BY c.client_fio
    """)
    clients = db.session.execute(query).fetchall()
    return render_template('admin/clients.html', clients=clients)

@clients_bp.route('/update/<phone>', methods=['POST'])
@admin_required
def update_client(phone):
    fio = request.form.get('fio', '').strip()
    bd = request.form.get('bd') or None
    address = request.form.get('address', '').strip() or None

    try:
        db.session.execute(
            text("""
                CALL sa8_update_client(
                    CAST(:phone AS VARCHAR), 
                    CAST(:fio AS VARCHAR), 
                    NULL, 
                    CAST(:bd AS DATE), 
                    CAST(:address AS VARCHAR)
                )
            """),
            {'phone': phone, 'fio': fio, 'bd': bd, 'address': address}
        )
        db.session.commit()
        flash('Данные клиента обновлены', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка: {e}', 'danger')

    return redirect(url_for('admin.clients.index'))

@clients_bp.route('/anonymize/<phone>', methods=['POST'])
@admin_required
def anonymize_client(phone):
    try:
        user = AppUser.query.filter_by(client_phone=phone).first()
        
        if user:
            db.session.delete(user)
            db.session.flush() # отправляем удаление в базу
            
        db.session.execute(
            text("CALL sa8_anonymize_client(CAST(:phone AS VARCHAR))"),
            {'phone': phone}
        )
            
        db.session.commit()
        flash('Клиент удален, вход в систему невозможен', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при удалении: {e}', 'danger')

    return redirect(url_for('admin.clients.index'))
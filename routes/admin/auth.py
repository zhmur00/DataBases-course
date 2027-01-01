import re
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
from models import db, AppUser
from db_api import get_db_connection
from sqlalchemy import text

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('role') == 'client':
        session.clear()
        flash('вы вышли из аккаунта клиента, чтобы войти как сотрудник', 'info')

    if session.get('role') == 'admin':
        return redirect(url_for('admin.dashboard.index'))

    if request.method == 'POST':
        login_text = request.form['login'].strip()
        password = request.form['password']
        
        user = AppUser.query.filter_by(login=login_text, role='admin', is_active=True).first()
        
        if user and user.check_password(password):
            session.clear()
            session['user_id'] = user.user_id
            session['login'] = user.login
            session['role'] = user.role
            session['admin_phone'] = user.admin_phone
            flash('вы вошли как администратор', 'success')
            return redirect(url_for('admin.dashboard.index'))
        else:
            flash('неверный логин или пароль', 'danger')
            return redirect(url_for('admin.auth.login'))
    
    return render_template('admin/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if session.get('role') == 'client':
        session.clear()
        flash('вы вышли из аккаунта клиента, чтобы зарегистрировать сотрудника', 'info')

    if session.get('role') == 'admin':
        return redirect(url_for('admin.dashboard.index'))

    if request.method == 'POST':
        login_text = request.form['login'].strip()
        password = request.form['password']
        phone_digits = request.form['phone_digits'].strip()
        fio = request.form['fio'].strip()
        position = request.form['position'].strip()
        
        if AppUser.query.filter_by(login=login_text).first():
            flash('этот логин уже занят', 'danger')
            return redirect(url_for('admin.auth.register'))
        
        if not re.match(r'^[0-9]{10}$', phone_digits):
            flash('телефон должен содержать ровно 10 цифр', 'danger')
            return redirect(url_for('admin.auth.register'))
        
        phone = '+7' + phone_digits
        
        conn = None
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "call sa8_add_admin(%s, %s, %s, %s)",
                (phone, fio, position, generate_password_hash(password))
            )
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            flash(f'ошибка при создании админа: {e}', 'danger')
            return redirect(url_for('admin.auth.register'))
        finally:
            if conn:
                conn.close()
        
        user = AppUser(login=login_text, role='admin', admin_phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('администратор успешно зарегистрирован!', 'success')
        return redirect(url_for('admin.auth.login'))
    
    return render_template('admin/register.html')
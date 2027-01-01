import re
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
from models import db, AppUser
from db_api import get_db_connection

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_text = request.form['login'].strip()
        password = request.form['password']
        
        user = AppUser.query.filter_by(login=login_text, is_active=True).first()
        
        if user and user.check_password(password):
            session['user_id'] = user.user_id
            session['login'] = user.login
            session['role'] = user.role
            session['client_phone'] = user.client_phone
            session['admin_phone'] = user.admin_phone
            flash('добро пожаловать!', 'success')
            return redirect(url_for('index'))
        else:
            flash('неверный логин или пароль', 'danger')
            return redirect(url_for('auth.login'))
    
    return render_template('login.html')

@auth_bp.route('/register/client', methods=['GET', 'POST'])
def register_client():
    if request.method == 'POST':
        login_text = request.form['login'].strip()
        password = request.form['password']
        phone_digits = request.form['phone_digits'].strip()
        fio = request.form['fio'].strip()
        bd = request.form.get('bd') or None
        address = request.form.get('address', '').strip() or None
        
        if AppUser.query.filter_by(login=login_text).first():
            flash('этот логин уже занят', 'danger')
            return redirect(url_for('auth.register_client'))
        
        if not re.match(r'^[0-9]{10}$', phone_digits):
            flash('телефон должен содержать ровно 10 цифр', 'danger')
            return redirect(url_for('auth.register_client'))
        
        phone = '+7' + phone_digits
        
        conn = None
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "call sa8_add_client(%s, %s, %s, %s, %s)",
                (phone, fio, generate_password_hash(password), bd, address)
            )
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            
            # Перехватываем ошибку дубликата телефона
            error_msg = str(e)
            if "sa8_client_pkey" in error_msg or "уже существует" in error_msg:
                flash('Пользователь с таким номером телефона уже зарегистрирован', 'danger')
            else:
                flash(f'ошибка при создании клиента: {e}', 'danger')
                
            return redirect(url_for('auth.register_client'))
        finally:
            if conn:
                conn.close()
        
        user = AppUser(login=login_text, role='client', client_phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('регистрация успешна! теперь войдите в систему.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('register_client.html')

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('вы вышли из системы', 'info')
    return redirect(url_for('catalog.catalog'))
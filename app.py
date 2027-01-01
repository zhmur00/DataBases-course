from flask import Flask, session, render_template, flash, redirect, url_for, request
from config import Config
from models import db, AppUser
from sqlalchemy import text
from routes.auth import auth_bp
from routes.catalog import catalog_bp
from routes.profile import profile_bp
from routes.admin import admin_bp

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

app.register_blueprint(auth_bp)
app.register_blueprint(catalog_bp)
app.register_blueprint(profile_bp)
app.register_blueprint(admin_bp)

@app.before_request
def check_user_session():
    # Если пользователь авторизован (есть user_id)
    if 'user_id' in session:
        # Ищем его в таблице app_users
        user = db.session.get(AppUser, session['user_id'])
        
        # Если его там нет (удалили) ИЛИ он заблокирован
        if not user or not user.is_active:
            session.clear()  # Очищаем сессию
            flash('Ваш аккаунт был удален или заблокирован', 'warning')
            
            # Если он не на странице логина — кидаем на логин
            if request.endpoint and request.endpoint not in ['auth.login', 'static']:
                return redirect(url_for('auth.login'))


@app.route('/')
def index():
    return render_template('index.html')


if __name__ == '__main__':
    app.run(debug=True)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# Минимальные модели, чтобы SQLAlchemy знал о существовании этих таблиц 
# и мог корректно проверить внешние ключи в AppUser
class Client(db.Model):
    __tablename__ = 'sa8_client'
    client_phone = db.Column(db.String(20), primary_key=True)

class Admin(db.Model):
    __tablename__ = 'sa8_admin'
    admin_phone = db.Column(db.String(20), primary_key=True)

class AppUser(db.Model):
    __tablename__ = 'app_users'  # <-- Исправлено: добавлены нижние подчеркивания
    
    user_id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    
    client_phone = db.Column(db.String(20), db.ForeignKey('sa8_client.client_phone'))
    admin_phone = db.Column(db.String(20), db.ForeignKey('sa8_admin.admin_phone'))
    
    is_active = db.Column(db.Boolean, default=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
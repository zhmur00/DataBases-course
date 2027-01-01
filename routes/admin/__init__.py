from flask import Blueprint
from functools import wraps
from flask import session, flash, redirect, url_for

admin_bp = Blueprint('admin', __name__, url_prefix='/staff-portal')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            session.clear()
            flash('доступ запрещен. авторизуйтесь как администратор', 'danger')
            return redirect(url_for('admin.auth.login'))
        return f(*args, **kwargs)
    return decorated_function

from . import auth
from . import dashboard
from . import orders
from . import catalog
from . import clients

admin_bp.register_blueprint(auth.auth_bp)
admin_bp.register_blueprint(dashboard.dashboard_bp)
admin_bp.register_blueprint(orders.orders_bp)
admin_bp.register_blueprint(catalog.catalog_bp)
admin_bp.register_blueprint(clients.clients_bp)
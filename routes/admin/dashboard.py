from flask import Blueprint, render_template, request
from models import db
from sqlalchemy import text
from datetime import datetime, timedelta
from . import admin_required

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@admin_required
def index():
    period = request.args.get('period', 'month')
    
    end_date = datetime.now()
    if period == 'week':
        start_date = end_date - timedelta(days=7)
    elif period == 'month':
        start_date = end_date - timedelta(days=30)
    elif period == 'half_year':
        start_date = end_date - timedelta(days=182)
    elif period == 'year':
        start_date = end_date - timedelta(days=365)
    else:
        start_date = end_date - timedelta(days=30)

    try:
        query = text("""
            SELECT * FROM fn_top_products_by_sales(
                CAST(:start_date AS TIMESTAMP), 
                CAST(:end_date AS TIMESTAMP), 
                5
            )
        """)
        top_products = db.session.execute(query, {
            'start_date': start_date,
            'end_date': end_date
        }).fetchall()
    except Exception as e:
        top_products = []
        print(f"Ошибка при вызове функции: {e}")

    return render_template(
        'admin/dashboard.html', 
        top_products=top_products, 
        current_period=period
    )
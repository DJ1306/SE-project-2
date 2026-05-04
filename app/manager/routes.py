import logging

from flask import Blueprint, render_template, flash, redirect, url_for
from flask_login import current_user
from app.utils import manager_required
from app import db
from app.models import Company, User, EmployeeProfile, Task

logger = logging.getLogger(__name__)

manager_bp = Blueprint('manager', __name__, url_prefix='/manager')


@manager_bp.route('/dashboard')
@manager_required
def dashboard():
    try:
        company = Company.query.get(current_user.company_id)
        company_name = company.name if company else 'N/A'
    except Exception as e:
        logger.error('Error loading manager dashboard: %s', e)
        company_name = 'N/A'
        flash('Could not load company information.', 'warning')
    return render_template('manager/dashboard.html',
                           company_name=company_name)


# ──────────────────────────────────────────────
#  Employees List  –  GET
# ──────────────────────────────────────────────
@manager_bp.route('/employees')
@manager_required
def employees():
    try:
        company = Company.query.get(current_user.company_id)
        company_name = company.name if company else 'N/A'

        # All employees in the same company
        emp_users = User.query.filter_by(
            company_id=current_user.company_id,
            role='employee',
        ).all()

        employee_data = []
        for user in emp_users:
            profile = EmployeeProfile.query.filter_by(user_id=user.id).first()
            task_count = Task.query.filter_by(assigned_to=user.id).count()
            active_tasks = Task.query.filter(
                Task.assigned_to == user.id,
                Task.status.in_(['pending', 'in_progress']),
            ).count()

            # Workload label
            if active_tasks <= 2:
                workload = 'low'
            elif active_tasks <= 5:
                workload = 'medium'
            else:
                workload = 'high'

            employee_data.append({
                'user': user,
                'profile': profile,
                'task_count': task_count,
                'active_tasks': active_tasks,
                'workload': workload,
            })

        return render_template(
            'manager/employees.html',
            employees=employee_data,
            company_name=company_name,
        )
    except Exception as e:
        logger.error('Error loading employees list: %s', e)
        flash('Could not load employee data. Please try again.', 'danger')
        return redirect(url_for('manager.dashboard'))

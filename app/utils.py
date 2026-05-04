from functools import wraps
from flask import redirect, url_for, flash, abort
from flask_login import current_user


def manager_required(f):
    """Allow access only to authenticated users with role == 'manager'."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if current_user.role != 'manager':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def employee_required(f):
    """Allow access only to authenticated users with role == 'employee'."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if current_user.role != 'employee':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

import logging
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
from app.models import User, Company, EmployeeProfile
from app.notifications.mailer import send_welcome_email, send_employee_joined_email

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


# --------------- Register ---------------
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        role = request.form.get('role', 'employee')
        action = request.form.get('action', 'create_company')
        company_name = request.form.get('company_name', '').strip()
        company_code = request.form.get('company_code', '').strip()

        # ---------- validation ----------
        if not name or not email or not password:
            flash('Please fill in all required fields.', 'danger')
            return redirect(url_for('auth.register'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('auth.register'))

        # ---------- company resolution ----------
        try:
            company = None
            if action == 'create_company':
                if not company_name:
                    flash('Please provide a company name.', 'danger')
                    return redirect(url_for('auth.register'))
                company = Company(name=company_name)
                db.session.add(company)
                db.session.flush()  # get company.id before commit
            else:  # join_company
                if not company_code:
                    flash('Please provide a company code.', 'danger')
                    return redirect(url_for('auth.register'))
                # company_code is treated as company name for lookup
                company = Company.query.filter_by(name=company_code).first()
                if not company:
                    flash('Company not found. Check the company code/name.', 'danger')
                    return redirect(url_for('auth.register'))

            # ---------- create user ----------
            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role=role,
                company_id=company.id,
            )
            db.session.add(user)
            db.session.flush()

            # ---------- employee profile ----------
            if role == 'employee':
                profile = EmployeeProfile(user_id=user.id, skills=[], current_workload=0)
                db.session.add(profile)

            db.session.commit()

            # ── Send welcome email (never breaks registration) ──
            try:
                send_welcome_email(user)
            except Exception as e:
                logger.error('Welcome email failed for %s: %s', user.email, e)

            # ── Notify manager when an employee joins ──
            if role == 'employee':
                try:
                    mgr = User.query.filter_by(
                        company_id=company.id, role='manager').first()
                    if mgr:
                        send_employee_joined_email(mgr, user, company)
                except Exception as e:
                    logger.error('Employee-joined email failed: %s', e)

            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))

        except Exception as e:
            db.session.rollback()
            flash('Registration failed due to a server error. Please try again.', 'danger')
            import logging
            logging.getLogger(__name__).error('Registration error: %s', e)
            return redirect(url_for('auth.register'))

    return render_template('auth/register.html')


# --------------- Login ---------------
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f'Welcome back, {user.name}!', 'success')
            return _redirect_by_role(user)

        flash('Invalid email or password.', 'danger')
        return redirect(url_for('auth.login'))

    return render_template('auth/login.html')


# --------------- Logout ---------------
@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


# --------------- Helper ---------------
def _redirect_by_role(user):
    if user.role == 'manager':
        return redirect(url_for('manager.dashboard'))
    return redirect(url_for('employee.dashboard'))

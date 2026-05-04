import logging

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from app.utils import employee_required
from app.models import Task, EmployeeProfile
from app import db

logger = logging.getLogger(__name__)

employee_bp = Blueprint('employee', __name__, url_prefix='/employee')

# All available skill options
SKILL_CHOICES = [
    'Python', 'React', 'Node.js', 'ML', 'DevOps', 'SQL',
    'Java', 'Flutter', 'JavaScript', 'TypeScript', 'Docker',
    'AWS', 'Go', 'C++', 'Ruby', 'PHP', 'Swift', 'Kotlin',
]

DOMAIN_CHOICES = ['frontend', 'backend', 'fullstack', 'ml', 'devops']


# ──────────────────────────────────────────────
#  Profile  –  GET / POST
# ──────────────────────────────────────────────
@employee_bp.route('/profile', methods=['GET', 'POST'])
@employee_required
def profile():
    try:
        emp_profile = EmployeeProfile.query.filter_by(user_id=current_user.id).first()

        # Auto-create profile if it was somehow missed during registration
        if emp_profile is None:
            emp_profile = EmployeeProfile(user_id=current_user.id, skills=[], current_workload=0)
            db.session.add(emp_profile)
            db.session.commit()

        if request.method == 'POST':
            try:
                # ---- Skills (multi-select OR comma-separated text) ----
                selected_skills = request.form.getlist('skills')          # from checkboxes
                extra_skills = request.form.get('extra_skills', '').strip()
                if extra_skills:
                    for s in extra_skills.split(','):
                        s = s.strip()
                        if s and s not in selected_skills:
                            selected_skills.append(s)
                emp_profile.skills = selected_skills

                # ---- Experience years ----
                try:
                    exp = int(request.form.get('experience_years', 0))
                    emp_profile.experience_years = max(1, min(exp, 15))
                except (ValueError, TypeError):
                    emp_profile.experience_years = 1

                # ---- Preferred domain ----
                domain = request.form.get('preferred_domain', '')
                if domain in DOMAIN_CHOICES:
                    emp_profile.preferred_domain = domain

                db.session.commit()
                flash('Profile updated successfully!', 'success')
            except Exception as e:
                db.session.rollback()
                logger.error('Error updating employee profile: %s', e)
                flash('Could not update your profile. Please try again.', 'danger')
            return redirect(url_for('employee.profile'))

        return render_template(
            'employee/profile.html',
            profile=emp_profile,
            skill_choices=SKILL_CHOICES,
            domain_choices=DOMAIN_CHOICES,
        )
    except Exception as e:
        db.session.rollback()
        logger.error('Error loading employee profile: %s', e)
        flash('Could not load your profile. Please try again.', 'danger')
        return redirect(url_for('employee.dashboard'))


# ──────────────────────────────────────────────
#  Dashboard  –  GET
# ──────────────────────────────────────────────
@employee_bp.route('/dashboard')
@employee_required
def dashboard():
    try:
        emp_profile = EmployeeProfile.query.filter_by(user_id=current_user.id).first()

        # Auto-create profile if missing
        if emp_profile is None:
            emp_profile = EmployeeProfile(user_id=current_user.id, skills=[], current_workload=0)
            db.session.add(emp_profile)
            db.session.commit()

        tasks = Task.query.filter_by(assigned_to=current_user.id).all()

        # ---- Profile completeness (%) ----
        filled = 0
        total = 3  # skills, experience_years, preferred_domain
        if emp_profile.skills:
            filled += 1
        if emp_profile.experience_years and emp_profile.experience_years > 0:
            filled += 1
        if emp_profile.preferred_domain:
            filled += 1
        completeness = int((filled / total) * 100)

        # ---- Workload level ----
        active_count = sum(1 for t in tasks if t.status in ('pending', 'in_progress'))
        if active_count <= 2:
            workload_level = 'low'
        elif active_count <= 5:
            workload_level = 'medium'
        else:
            workload_level = 'high'

        # Update stored workload
        emp_profile.current_workload = active_count
        db.session.commit()

        return render_template(
            'employee/dashboard.html',
            profile=emp_profile,
            tasks=tasks,
            completeness=completeness,
            workload_level=workload_level,
            active_count=active_count,
        )
    except Exception as e:
        db.session.rollback()
        logger.error('Error loading employee dashboard: %s', e)
        flash('Could not load dashboard data. Please try again.', 'danger')
        return render_template(
            'employee/dashboard.html',
            profile=None,
            tasks=[],
            completeness=0,
            workload_level='low',
            active_count=0,
        )

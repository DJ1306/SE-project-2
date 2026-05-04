import logging
from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, abort
from flask_login import current_user
from app import db
from app.models import Task, User, EmployeeProfile, Performance
from app.utils import manager_required, employee_required
from app.notifications.mailer import send_task_assignment_email, send_task_completion_email, send_task_inprogress_email

logger = logging.getLogger(__name__)

tasks_bp = Blueprint('tasks', __name__, url_prefix='/manager/tasks')
emp_tasks_bp = Blueprint('emp_tasks', __name__, url_prefix='/employee/tasks')

SKILL_CHOICES = [
    'Python', 'React', 'Node.js', 'ML', 'DevOps', 'SQL', 'Java', 'Flutter',
]


# ──────────────────────────────────────────────────────────────
#  Helper: guarantee every employee has an EmployeeProfile
# ──────────────────────────────────────────────────────────────
def _ensure_profile(user):
    """Return the EmployeeProfile for *user*, creating one if missing."""
    profile = EmployeeProfile.query.filter_by(user_id=user.id).first()
    if profile is None:
        profile = EmployeeProfile(
            user_id=user.id,
            skills=[],
            current_workload=0,
        )
        db.session.add(profile)
        db.session.flush()          # so profile.id is available immediately
    return profile


# ╔═══════════════════════════════════════════════╗
# ║  MANAGER  TASK  ROUTES   (/manager/tasks)     ║
# ╚═══════════════════════════════════════════════╝


# ──────────────────────────────────────────────
#  CREATE  –  GET / POST
# ──────────────────────────────────────────────
@tasks_bp.route('/create', methods=['GET', 'POST'])
@manager_required
def create():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        required_skills = request.form.getlist('required_skills')
        difficulty = request.form.get('difficulty', 'medium')
        deadline_str = request.form.get('deadline', '').strip()

        # ── validation ──
        if not title:
            flash('Task title is required.', 'danger')
            return redirect(url_for('tasks.create'))

        deadline = None
        if deadline_str:
            try:
                deadline = datetime.strptime(deadline_str, '%Y-%m-%d')
            except ValueError:
                flash('Invalid deadline format.', 'danger')
                return redirect(url_for('tasks.create'))

        try:
            task = Task(
                title=title,
                description=description,
                required_skills=required_skills,
                difficulty=difficulty,
                deadline=deadline,
                status='pending',
                created_by=current_user.id,
                company_id=current_user.company_id,
            )
            db.session.add(task)
            db.session.commit()

            flash('Task created successfully!', 'success')
            return redirect(url_for('tasks.recommend', task_id=task.id))

        except Exception as e:
            db.session.rollback()
            logger.error('Error creating task: %s', e)
            flash('Could not create the task. Please try again.', 'danger')
            return redirect(url_for('tasks.create'))

    return render_template(
        'manager/task_create.html',
        skill_choices=SKILL_CHOICES,
    )


# ──────────────────────────────────────────────
#  RECOMMEND  –  GET  (ML-powered)
# ──────────────────────────────────────────────
@tasks_bp.route('/<int:task_id>/recommend')
@manager_required
def recommend(task_id):
    """Use the ML engine to rank employees for this task."""
    task = Task.query.get_or_404(task_id)
    if task.company_id != current_user.company_id:
        abort(403)

    # ── Build task dict for MLEngine ──
    task_dict = {
        'required_skills': task.required_skills or [],
        'difficulty': task.difficulty or 'medium',
        'estimated_days': 10.0,   # default; could be a Task column later
    }
    if task.deadline:
        delta = (task.deadline - datetime.utcnow()).days
        if delta > 0:
            task_dict['estimated_days'] = float(delta)

    # ── Fetch employees in same company ──
    # Use an OUTER-join-like approach: query all employee users,
    # then auto-create profiles for anyone missing one.
    emp_users = User.query.filter_by(
        company_id=current_user.company_id,
        role='employee',
    ).all()

    employees_list = []
    for user in emp_users:
        profile = _ensure_profile(user)
        employees_list.append({
            'user_id': user.id,
            'name': user.name,
            'skills': profile.skills or [],
            'experience_years': profile.experience_years or 0,
            'performance_score': profile.performance_score or 0,
            'avg_completion_time': profile.avg_completion_time or 0,
            'bug_rate': profile.bug_rate or 0,
            'current_workload': profile.current_workload or 0,
            'preferred_domain': profile.preferred_domain or '',
        })

    # Commit any auto-created profiles
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error('Error committing auto-created profiles: %s', e)

    # ── Run ML recommendation (lazy-import to avoid circular imports) ──
    recommendations = []
    try:
        from app.ml import ml_engine
        if ml_engine._models_loaded() and employees_list:
            recommendations = ml_engine.recommend_employees(task_dict, employees_list)
    except Exception as e:
        logger.error('ML recommendation failed for task #%d: %s', task_id, e)
        flash('AI recommendation unavailable — showing employees without ranking.', 'warning')
        # Provide a fallback: list employees alphabetically without ML scores
        for emp in employees_list:
            recommendations.append({
                'user_id': emp['user_id'],
                'name': emp['name'],
                'confidence_score': 0,
                'predicted_days': 0,
                'bug_risk': 'unknown',
                'workload_score': 0,
                'skills_match_score': 0,
                'reasons': ['ML models unavailable — manual review recommended'],
            })

    return render_template(
        'manager/recommend.html',
        task=task,
        recommendations=recommendations,
        now=datetime.utcnow(),
    )


# ──────────────────────────────────────────────
#  LIST  –  GET
# ──────────────────────────────────────────────
@tasks_bp.route('/')
@manager_required
def list_tasks():
    try:
        status_filter = request.args.get('status', 'all')
        query = Task.query.filter_by(company_id=current_user.company_id)

        if status_filter in ('pending', 'in_progress', 'completed'):
            query = query.filter_by(status=status_filter)

        tasks = query.order_by(Task.created_at.desc()).all()

        # Attach assignee name to each task for the template
        task_data = []
        for t in tasks:
            assignee = User.query.get(t.assigned_to) if t.assigned_to else None
            task_data.append({'task': t, 'assignee': assignee})

        return render_template(
            'manager/tasks_list.html',
            tasks=task_data,
            current_filter=status_filter,
            now=datetime.utcnow(),
        )
    except Exception as e:
        logger.error('Error loading tasks list: %s', e)
        flash('Could not load tasks. Please try again.', 'danger')
        return redirect(url_for('manager.dashboard'))


# ──────────────────────────────────────────────
#  DETAIL  –  GET
# ──────────────────────────────────────────────
@tasks_bp.route('/<int:task_id>')
@manager_required
def detail(task_id):
    task = Task.query.get_or_404(task_id)
    if task.company_id != current_user.company_id:
        abort(403)

    assignee = User.query.get(task.assigned_to) if task.assigned_to else None
    creator = User.query.get(task.created_by)

    # Employees available for assignment (same company)
    available = User.query.filter_by(
        company_id=current_user.company_id,
        role='employee',
    ).all()

    return render_template(
        'manager/task_detail.html',
        task=task,
        assignee=assignee,
        creator=creator,
        available_employees=available,
        now=datetime.utcnow(),
    )


# ──────────────────────────────────────────────
#  ASSIGN  –  POST  (returns JSON)
# ──────────────────────────────────────────────
@tasks_bp.route('/<int:task_id>/assign', methods=['POST'])
@manager_required
def assign(task_id):
    task = Task.query.get_or_404(task_id)
    if task.company_id != current_user.company_id:
        return jsonify(success=False, error='Forbidden'), 403

    data = request.get_json(silent=True) or {}
    employee_id = data.get('employee_id') or request.form.get('employee_id')
    predicted_days = data.get('predicted_days')   # from ML recommendation

    if not employee_id:
        return jsonify(success=False, error='employee_id is required'), 400

    try:
        employee_id = int(employee_id)
    except (TypeError, ValueError):
        return jsonify(success=False, error='Invalid employee_id format'), 400

    employee = User.query.get(employee_id)
    if not employee or employee.company_id != current_user.company_id or employee.role != 'employee':
        return jsonify(success=False, error='Invalid employee'), 400

    try:
        # Update task
        task.assigned_to = employee.id
        task.status = 'in_progress'
        task.assigned_at = datetime.utcnow()          # record assignment time

        # Set ML-predicted time if provided
        if predicted_days is not None:
            try:
                task.predicted_time = float(predicted_days)
            except (TypeError, ValueError):
                pass

        # Update workload — auto-create profile if missing
        profile = _ensure_profile(employee)
        profile.current_workload = (profile.current_workload or 0) + 1

        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error('Error assigning task #%d: %s', task.id, e)
        return jsonify(success=False, error='Failed to assign task. Please try again.'), 500

    # ── Send assignment email (failure must NOT break the assignment) ──
    try:
        predicted = task.predicted_time or 0
        send_task_assignment_email(
            employee_user=employee,
            task=task,
            predicted_days=predicted,
            manager_name=current_user.name,
        )
    except Exception as e:
        # Log the error but do NOT roll back the assignment
        logger.error(
            'Failed to send assignment email for task #%d: %s', task.id, e)

    return jsonify(success=True, message=f'Task assigned to {employee.name}')


# ╔═══════════════════════════════════════════════╗
# ║  EMPLOYEE  TASK  ROUTES  (/employee/tasks)     ║
# ╚═══════════════════════════════════════════════╝


# ──────────────────────────────────────────────
#  MY TASKS  –  GET
# ──────────────────────────────────────────────
@emp_tasks_bp.route('/')
@employee_required
def my_tasks():
    try:
        status_filter = request.args.get('status', 'all')
        query = Task.query.filter_by(assigned_to=current_user.id)

        if status_filter in ('pending', 'in_progress', 'completed'):
            query = query.filter_by(status=status_filter)

        tasks = query.order_by(Task.created_at.desc()).all()

        return render_template(
            'employee/tasks_list.html',
            tasks=tasks,
            current_filter=status_filter,
            now=datetime.utcnow(),
        )
    except Exception as e:
        logger.error('Error loading employee tasks: %s', e)
        flash('Could not load your tasks. Please try again.', 'danger')
        return redirect(url_for('employee.dashboard'))


# ──────────────────────────────────────────────
#  TASK DETAIL  –  GET
# ──────────────────────────────────────────────
@emp_tasks_bp.route('/<int:task_id>')
@employee_required
def task_detail(task_id):
    task = Task.query.get_or_404(task_id)
    if task.assigned_to != current_user.id:
        abort(403)

    creator = User.query.get(task.created_by)
    profile = EmployeeProfile.query.filter_by(user_id=current_user.id).first()

    return render_template(
        'employee/task_detail.html',
        task=task,
        creator=creator,
        profile=profile,
        now=datetime.utcnow(),
    )


# ──────────────────────────────────────────────
#  UPDATE STATUS  –  POST  (returns JSON)
# ──────────────────────────────────────────────
@emp_tasks_bp.route('/<int:task_id>/update', methods=['POST'])
@employee_required
def update_status(task_id):
    task = Task.query.get_or_404(task_id)
    if task.assigned_to != current_user.id:
        return jsonify(success=False, error='Forbidden'), 403

    data = request.get_json(silent=True) or {}
    new_status = data.get('status', '').strip()

    try:
        bugs_found = int(data.get('bugs_found', 0))
    except (TypeError, ValueError):
        bugs_found = 0

    if new_status not in ('in_progress', 'completed'):
        return jsonify(success=False, error='Invalid status'), 400

    # Auto-create profile if somehow missing
    profile = _ensure_profile(current_user)

    try:
        # ── Transition to in_progress ──
        if new_status == 'in_progress':
            task.status = 'in_progress'
            db.session.commit()

            # ── Notify manager that employee started the task ──
            try:
                manager = User.query.get(task.created_by)
                if manager:
                    send_task_inprogress_email(manager, current_user, task)
            except Exception as e:
                logger.error('In-progress email failed for task #%d: %s', task.id, e)

            return jsonify(
                success=True,
                new_performance_score=profile.performance_score or 0,
            )

        # ── Transition to completed ──
        now = datetime.utcnow()
        task.status = 'completed'
        task.completed_at = now

        # actual_time = days between ASSIGNMENT and completion
        # Use assigned_at if available, fall back to created_at
        assigned_at = task.assigned_at or task.created_at
        delta = (now - assigned_at).total_seconds() / 86400.0  # in days
        task.actual_time = round(delta, 2)

        # ── Efficiency score ──
        predicted = task.predicted_time or delta  # fallback if no prediction
        if predicted > 0:
            time_diff_pct = abs(delta - predicted) / predicted * 100
        else:
            time_diff_pct = 0
        efficiency = max(0, 100 - (time_diff_pct * 0.5) - (bugs_found * 5))

        # ── Performance record ──
        perf = Performance(
            employee_id=profile.id,
            task_id=task.id,
            actual_time=task.actual_time,
            predicted_time=predicted,
            bugs_found=bugs_found,
            efficiency_score=round(efficiency, 2),
        )
        db.session.add(perf)

        # ── Recalculate EmployeeProfile aggregates ──
        _recalculate_profile(profile)

        db.session.commit()
    except Exception as e:
        db.session.rollback()
        logger.error('Error updating task #%d status: %s', task.id, e)
        return jsonify(success=False, error='Failed to update task status. Please try again.'), 500

    # ── Send completion email to the task's manager ──
    try:
        manager = User.query.get(task.created_by)
        if manager:
            send_task_completion_email(
                manager_user=manager,
                task=task,
                performance_record=perf,
            )
    except Exception as e:
        # Log the error but do NOT break the completion response
        logger.error(
            'Failed to send completion email for task #%d: %s', task.id, e)

    return jsonify(
        success=True,
        new_performance_score=round(profile.performance_score or 0, 2),
    )


def _recalculate_profile(profile):
    """Recalculate performance_score, avg_completion_time, bug_rate,
    and current_workload for the given EmployeeProfile."""

    # Last 10 performance records (most recent first)
    recent = (
        Performance.query
        .filter_by(employee_id=profile.id)
        .order_by(Performance.created_at.desc())
        .limit(10)
        .all()
    )

    if recent:
        # Weighted avg: more-recent records get higher weight
        total_w = 0
        weighted_sum = 0
        for i, p in enumerate(recent):
            w = len(recent) - i  # newest = highest weight
            weighted_sum += (p.efficiency_score or 0) * w
            total_w += w
        profile.performance_score = round(weighted_sum / total_w, 2) if total_w else 0

        # avg completion time (last 10)
        times = [p.actual_time for p in recent if p.actual_time is not None]
        profile.avg_completion_time = round(sum(times) / len(times), 2) if times else 0

    # bug_rate = total bugs / total completed tasks (lifetime)
    all_perfs = Performance.query.filter_by(employee_id=profile.id).all()
    total_bugs = sum(p.bugs_found or 0 for p in all_perfs)
    total_tasks = len(all_perfs)
    profile.bug_rate = round(total_bugs / total_tasks, 2) if total_tasks else 0

    # current_workload = count of in_progress tasks assigned to this user
    profile.current_workload = Task.query.filter_by(
        assigned_to=profile.user_id,
        status='in_progress',
    ).count()

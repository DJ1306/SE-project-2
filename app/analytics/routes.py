"""
app/analytics/routes.py
────────────────────────
Manager-only analytics dashboard — aggregates company-wide
task metrics, performance leaderboards, and trend data.
"""

import logging

from flask import Blueprint, render_template, flash, redirect, url_for
from flask_login import current_user
from sqlalchemy import func

from app import db
from app.models import Task, User, EmployeeProfile, Performance
from app.utils import manager_required

logger = logging.getLogger(__name__)

analytics_bp = Blueprint('analytics', __name__, url_prefix='/analytics')


@analytics_bp.route('/dashboard')
@manager_required
def dashboard():
    """Render the analytics dashboard for the current manager's company."""
    try:
        company_id = current_user.company_id

        # ── 1. Task counts ──────────────────────────────────────────────
        all_tasks = Task.query.filter_by(company_id=company_id).all()
        total_tasks = len(all_tasks)
        completed_tasks = sum(1 for t in all_tasks if t.status == 'completed')
        in_progress_tasks = sum(1 for t in all_tasks if t.status == 'in_progress')
        pending_tasks = sum(1 for t in all_tasks if t.status == 'pending')

        # ── 2. Avg completion time (completed tasks only) ────────────────
        completed_times = [t.actual_time for t in all_tasks
                           if t.status == 'completed' and t.actual_time is not None]
        avg_completion_time = round(
            sum(completed_times) / len(completed_times), 2
        ) if completed_times else 0.0

        # ── 3. Employee profiles + users in this company ─────────────────
        emp_data = (
            db.session.query(EmployeeProfile, User)
            .join(User, EmployeeProfile.user_id == User.id)
            .filter(User.company_id == company_id, User.role == 'employee')
            .all()
        )

        # ── 4. Top performer (highest performance_score) ─────────────────
        top_performer = None
        most_efficient = None
        if emp_data:
            sorted_by_score = sorted(
                emp_data, key=lambda x: x[0].performance_score or 0, reverse=True
            )
            top_performer = {
                'name': sorted_by_score[0][1].name,
                'score': round(sorted_by_score[0][0].performance_score or 0, 2),
            }

            # ── 5. Most efficient (lowest avg_completion_time, > 0) ──────
            with_times = [(p, u) for p, u in emp_data
                          if p.avg_completion_time and p.avg_completion_time > 0]
            if with_times:
                fastest = min(with_times, key=lambda x: x[0].avg_completion_time)
                most_efficient = {
                    'name': fastest[1].name,
                    'avg_time': round(fastest[0].avg_completion_time, 2),
                }

        # ── 6. Workload distribution ─────────────────────────────────────
        workload_distribution = {}
        for profile, user in emp_data:
            wl = profile.current_workload or 0
            if wl <= 2:
                level = 'low'
            elif wl <= 5:
                level = 'medium'
            else:
                level = 'high'
            workload_distribution[user.name] = {
                'count': wl,
                'level': level,
            }

        # ── 7. Task completion by difficulty ─────────────────────────────
        task_completion_by_difficulty = {'easy': 0, 'medium': 0, 'hard': 0}
        for t in all_tasks:
            if t.status == 'completed':
                diff = (t.difficulty or 'medium').lower()
                if diff in task_completion_by_difficulty:
                    task_completion_by_difficulty[diff] += 1

        # ── 8. Performance trend (last 10 records, company-wide) ─────────
        # Get employee profile IDs for this company
        profile_ids = [p.id for p, _ in emp_data]
        performance_trend = []
        if profile_ids:
            recent_perfs = (
                Performance.query
                .filter(Performance.employee_id.in_(profile_ids))
                .order_by(Performance.created_at.desc())
                .limit(10)
                .all()
            )
            # Reverse so the chart goes old → new (left → right)
            for perf in reversed(recent_perfs):
                performance_trend.append({
                    'date': perf.created_at.strftime('%b %d') if perf.created_at else '—',
                    'score': round(perf.efficiency_score or 0, 1),
                })

        # ── 9. Bug stats ─────────────────────────────────────────────────
        all_perfs = (
            Performance.query
            .filter(Performance.employee_id.in_(profile_ids))
            .all()
        ) if profile_ids else []

        total_bugs = sum(p.bugs_found or 0 for p in all_perfs)
        avg_bugs_per_task = round(
            total_bugs / len(all_perfs), 2
        ) if all_perfs else 0.0

        # Cleanest developer: employee with lowest bug_rate
        cleanest_dev = None
        employees_with_tasks = [(p, u) for p, u in emp_data
                                if Performance.query.filter_by(employee_id=p.id).count() > 0]
        if employees_with_tasks:
            cleanest = min(employees_with_tasks, key=lambda x: x[0].bug_rate or 0)
            cleanest_dev = cleanest[1].name

        bug_stats = {
            'total_bugs': total_bugs,
            'avg_bugs_per_task': avg_bugs_per_task,
            'cleanest_dev': cleanest_dev or '—',
        }

        # ── 10. Leaderboard ──────────────────────────────────────────────
        leaderboard = []
        for profile, user in emp_data:
            tasks_completed = Task.query.filter_by(
                assigned_to=user.id, status='completed'
            ).count()
            leaderboard.append({
                'name': user.name,
                'performance_score': round(profile.performance_score or 0, 2),
                'tasks_completed': tasks_completed,
                'avg_time': round(profile.avg_completion_time or 0, 2),
                'bug_rate': round(profile.bug_rate or 0, 2),
            })
        # Sort by performance score descending
        leaderboard.sort(key=lambda x: x['performance_score'], reverse=True)

        # ── 11. Completion rate percentage ───────────────────────────────
        completion_rate = round(
            (completed_tasks / total_tasks * 100) if total_tasks else 0, 1
        )

        return render_template(
            'analytics/dashboard.html',
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
            in_progress_tasks=in_progress_tasks,
            pending_tasks=pending_tasks,
            avg_completion_time=avg_completion_time,
            completion_rate=completion_rate,
            top_performer=top_performer,
            most_efficient=most_efficient,
            workload_distribution=workload_distribution,
            task_completion_by_difficulty=task_completion_by_difficulty,
            performance_trend=performance_trend,
            bug_stats=bug_stats,
            leaderboard=leaderboard,
        )

    except Exception as e:
        logger.error('Error loading analytics dashboard: %s', e)
        flash('Could not load analytics data. Please try again.', 'danger')
        return redirect(url_for('manager.dashboard'))

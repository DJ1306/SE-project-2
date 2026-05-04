"""
app/notifications/mailer.py
────────────────────────────
Email notification system powered by Flask-Mail.

NOTE: If MAIL_USERNAME is not configured (still set to the placeholder
      'your-email@gmail.com'), all send helpers will skip silently so
      the application keeps working without a real SMTP account.
"""

from flask import current_app
from flask_mail import Message
from app import mail


# ──────────────────────────────────────────────────────────────
#  Initializer (called from create_app if extra setup is needed)
# ──────────────────────────────────────────────────────────────
def init_mail(app):
    """Initialize Flask-Mail with the given Flask application.

    Flask-Mail is already initialised via ``mail.init_app(app)`` inside
    ``create_app``, so this helper exists for any future one-time setup
    (custom templates, connection pooling, etc.).
    """
    # Mail instance is already bound in app/__init__.py.
    # This function can be extended later for additional configuration.
    app.logger.info('[Mailer] Flask-Mail initialised with server %s:%s',
                    app.config.get('MAIL_SERVER'),
                    app.config.get('MAIL_PORT'))


# ──────────────────────────────────────────────────────────────
#  Internal helper
# ──────────────────────────────────────────────────────────────
def _mail_configured():
    """Return True only when the admin has replaced the placeholder creds."""
    username = current_app.config.get('MAIL_USERNAME', '')
    return username and username != 'your-email@gmail.com'


# ──────────────────────────────────────────────────────────────
#  1.  Task-Assignment email  →  sent to employee
# ──────────────────────────────────────────────────────────────
def send_task_assignment_email(employee_user, task, predicted_days, manager_name):
    """Send an HTML email to an employee when a task is assigned.

    Parameters
    ----------
    employee_user : User   – the employee User model object
    task          : Task   – the Task model object
    predicted_days: float  – ML-predicted completion days
    manager_name  : str    – name of the assigning manager
    """
    # NOTE: If MAIL_USERNAME is not configured, skip sending silently.
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping assignment email.')
        return

    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')
    task_link = f"{base_url}/employee/tasks/{task.id}"

    subject = f"New Task Assigned: {task.title}"

    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f6f9; margin: 0; padding: 0; }}
            .container {{ max-width: 600px; margin: 30px auto; background: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.08); }}
            .header {{ background: linear-gradient(135deg, #4f46e5, #7c3aed); color: #ffffff; padding: 28px 32px; }}
            .header h1 {{ margin: 0; font-size: 22px; font-weight: 600; }}
            .body {{ padding: 28px 32px; color: #333; line-height: 1.7; }}
            .body h2 {{ color: #4f46e5; font-size: 18px; margin-top: 0; }}
            .detail-table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
            .detail-table td {{ padding: 10px 14px; border-bottom: 1px solid #eee; font-size: 14px; }}
            .detail-table td:first-child {{ font-weight: 600; color: #555; width: 40%; }}
            .btn {{ display: inline-block; padding: 12px 28px; background: #4f46e5; color: #ffffff !important; text-decoration: none; border-radius: 8px; font-weight: 600; margin-top: 18px; }}
            .btn:hover {{ background: #4338ca; }}
            .footer {{ background: #f9fafb; padding: 20px 32px; text-align: center; color: #999; font-size: 12px; border-top: 1px solid #eee; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>📋 New Task Assigned</h1>
            </div>
            <div class="body">
                <h2>Hello, {employee_user.name}!</h2>
                <p>You have been assigned a new task. Please review the details below and get started.</p>

                <table class="detail-table">
                    <tr><td>Task Title</td><td><strong>{task.title}</strong></td></tr>
                    <tr><td>Description</td><td>{task.description or '—'}</td></tr>
                    <tr><td>Difficulty</td><td>{(task.difficulty or 'medium').capitalize()}</td></tr>
                    <tr><td>Deadline</td><td>{task.deadline.strftime('%B %d, %Y') if task.deadline else 'No deadline'}</td></tr>
                    <tr><td>Predicted Completion</td><td><strong>{predicted_days:.1f} days</strong> <em>(AI estimate)</em></td></tr>
                    <tr><td>Assigned By</td><td>{manager_name}</td></tr>
                </table>

                <a href="{task_link}" class="btn">View Task →</a>
            </div>
            <div class="footer">
                <p>AgileAI – Intelligent Project Management</p>
                <p>This is an automated notification. Please do not reply to this email.</p>
            </div>
        </div>
    </body>
    </html>
    """

    msg = Message(subject=subject, recipients=[employee_user.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] Assignment email sent to %s for task #%d',
                            employee_user.email, task.id)


# ──────────────────────────────────────────────────────────────
#  2.  Task-Completion email  →  sent to manager
# ──────────────────────────────────────────────────────────────
def send_task_completion_email(manager_user, task, performance_record):
    """Send an HTML email to a manager when an employee completes a task.

    Parameters
    ----------
    manager_user       : User         – the manager User model object
    task               : Task         – the completed Task model object
    performance_record : Performance  – the Performance record just created
    """
    # NOTE: If MAIL_USERNAME is not configured, skip sending silently.
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping completion email.')
        return

    from app.models import User
    employee = User.query.get(task.assigned_to)
    employee_name = employee.name if employee else 'Unknown'

    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')
    analytics_link = f"{base_url}/analytics"

    subject = f"Task Completed: {task.title} by {employee_name}"

    # Comparison helpers
    actual = performance_record.actual_time or 0
    predicted = performance_record.predicted_time or 0
    if predicted > 0:
        diff = actual - predicted
        diff_label = f"{abs(diff):.1f} days {'slower' if diff > 0 else 'faster'} than predicted"
    else:
        diff_label = "No prediction available"

    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f6f9; margin: 0; padding: 0; }}
            .container {{ max-width: 600px; margin: 30px auto; background: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 24px rgba(0,0,0,0.08); }}
            .header {{ background: linear-gradient(135deg, #059669, #10b981); color: #ffffff; padding: 28px 32px; }}
            .header h1 {{ margin: 0; font-size: 22px; font-weight: 600; }}
            .body {{ padding: 28px 32px; color: #333; line-height: 1.7; }}
            .body h2 {{ color: #059669; font-size: 18px; margin-top: 0; }}
            .detail-table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
            .detail-table td {{ padding: 10px 14px; border-bottom: 1px solid #eee; font-size: 14px; }}
            .detail-table td:first-child {{ font-weight: 600; color: #555; width: 40%; }}
            .score {{ font-size: 28px; font-weight: 700; color: #059669; }}
            .btn {{ display: inline-block; padding: 12px 28px; background: #059669; color: #ffffff !important; text-decoration: none; border-radius: 8px; font-weight: 600; margin-top: 18px; }}
            .btn:hover {{ background: #047857; }}
            .footer {{ background: #f9fafb; padding: 20px 32px; text-align: center; color: #999; font-size: 12px; border-top: 1px solid #eee; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>✅ Task Completed</h1>
            </div>
            <div class="body">
                <h2>Hi {manager_user.name},</h2>
                <p><strong>{employee_name}</strong> has completed the task <strong>"{task.title}"</strong>. Here is the performance summary:</p>

                <table class="detail-table">
                    <tr><td>Task Title</td><td><strong>{task.title}</strong></td></tr>
                    <tr><td>Completed By</td><td>{employee_name}</td></tr>
                    <tr><td>Actual Time</td><td>{actual:.1f} days</td></tr>
                    <tr><td>Predicted Time</td><td>{predicted:.1f} days</td></tr>
                    <tr><td>Comparison</td><td>{diff_label}</td></tr>
                    <tr><td>Efficiency Score</td><td><span class="score">{performance_record.efficiency_score:.1f}%</span></td></tr>
                    <tr><td>Bugs Found</td><td>{performance_record.bugs_found}</td></tr>
                </table>

                <a href="{analytics_link}" class="btn">View Analytics →</a>
            </div>
            <div class="footer">
                <p>AgileAI – Intelligent Project Management</p>
                <p>This is an automated notification. Please do not reply to this email.</p>
            </div>
        </div>
    </body>
    </html>
    """

    msg = Message(subject=subject, recipients=[manager_user.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] Completion email sent to %s for task #%d',
                            manager_user.email, task.id)


# ──────────────────────────────────────────────────────────────
#  3.  Welcome email  →  sent to new user after registration
# ──────────────────────────────────────────────────────────────
def send_welcome_email(user):
    """Send a welcome email after successful registration."""
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping welcome email.')
        return

    from app.models import Company
    company = Company.query.get(user.company_id)
    company_name = company.name if company else 'your company'
    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')

    if user.role == 'manager':
        role_message = (
            f'You created company: <strong>{company_name}</strong>. '
            'Share the company name with employees to let them join.'
        )
    else:
        role_message = (
            f'You joined <strong>{company_name}</strong>. '
            'Your manager will assign tasks soon.'
        )

    subject = f"Welcome to AgileAI, {user.name}!"
    html_body = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:0;">
<div style="max-width:600px;margin:30px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.08);">
  <div style="background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff;padding:28px 32px;">
    <h1 style="margin:0;font-size:22px;">🎉 Welcome to AgileAI!</h1>
  </div>
  <div style="padding:28px 32px;color:#333;line-height:1.7;">
    <h2 style="color:#6366f1;font-size:18px;margin-top:0;">Hello, {user.name}!</h2>
    <p>Your account has been created as <strong>{user.role.capitalize()}</strong>.</p>
    <p>{role_message}</p>
    <a href="{base_url}" style="display:inline-block;padding:14px 28px;background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff!important;text-decoration:none;border-radius:8px;font-weight:600;margin-top:18px;">Go to Dashboard →</a>
  </div>
  <div style="background:#f9fafb;padding:20px 32px;text-align:center;color:#999;font-size:12px;border-top:1px solid #eee;">
    <p>AgileAI Team</p><p>This is an automated notification. Please do not reply.</p>
  </div>
</div></body></html>"""

    msg = Message(subject=subject, recipients=[user.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] Welcome email sent to %s', user.email)


# ──────────────────────────────────────────────────────────────
#  4.  Employee-joined email  →  sent to manager
# ──────────────────────────────────────────────────────────────
def send_employee_joined_email(manager, employee, company):
    """Notify the manager when a new employee joins their company."""
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping joined email.')
        return

    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')
    team_link = f"{base_url}/manager/employees"

    subject = f"{employee.name} just joined your team!"
    html_body = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:0;">
<div style="max-width:600px;margin:30px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.08);">
  <div style="background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;padding:28px 32px;">
    <h1 style="margin:0;font-size:22px;">👋 New Team Member!</h1>
  </div>
  <div style="padding:28px 32px;color:#333;line-height:1.7;">
    <h2 style="color:#0ea5e9;font-size:18px;margin-top:0;">Hi {manager.name},</h2>
    <p>A new employee has joined <strong>{company.name}</strong>.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Name</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{employee.name}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Email</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{employee.email}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Company</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{company.name}</td></tr>
    </table>
    <a href="{team_link}" style="display:inline-block;padding:14px 28px;background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff!important;text-decoration:none;border-radius:8px;font-weight:600;margin-top:18px;">View Your Team →</a>
  </div>
  <div style="background:#f9fafb;padding:20px 32px;text-align:center;color:#999;font-size:12px;border-top:1px solid #eee;">
    <p>AgileAI Team</p><p>This is an automated notification. Please do not reply.</p>
  </div>
</div></body></html>"""

    msg = Message(subject=subject, recipients=[manager.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] Employee-joined email sent to %s', manager.email)


# ──────────────────────────────────────────────────────────────
#  5.  Task in-progress email  →  sent to manager
# ──────────────────────────────────────────────────────────────
def send_task_inprogress_email(manager, employee, task):
    """Notify manager when an employee starts working on a task."""
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping in-progress email.')
        return

    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')
    task_link = f"{base_url}/manager/tasks/{task.id}"
    deadline_str = task.deadline.strftime('%B %d, %Y') if task.deadline else 'No deadline'
    predicted_str = f"{task.predicted_time:.1f} days" if task.predicted_time else 'N/A'

    subject = f"{employee.name} started: {task.title}"
    html_body = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:0;">
<div style="max-width:600px;margin:30px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.08);">
  <div style="background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;padding:28px 32px;">
    <h1 style="margin:0;font-size:22px;">🚀 Task Started</h1>
  </div>
  <div style="padding:28px 32px;color:#333;line-height:1.7;">
    <h2 style="color:#0ea5e9;font-size:18px;margin-top:0;">Hi {manager.name},</h2>
    <p><strong>{employee.name}</strong> has started working on a task.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Task</td><td style="padding:10px 14px;border-bottom:1px solid #eee;"><strong>{task.title}</strong></td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Difficulty</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{(task.difficulty or 'medium').capitalize()}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Deadline</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{deadline_str}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Predicted Time</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{predicted_str}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Employee</td><td style="padding:10px 14px;border-bottom:1px solid #eee;">{employee.name}</td></tr>
    </table>
    <a href="{task_link}" style="display:inline-block;padding:14px 28px;background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff!important;text-decoration:none;border-radius:8px;font-weight:600;margin-top:18px;">View Task →</a>
  </div>
  <div style="background:#f9fafb;padding:20px 32px;text-align:center;color:#999;font-size:12px;border-top:1px solid #eee;">
    <p>AgileAI Team</p><p>This is an automated notification. Please do not reply.</p>
  </div>
</div></body></html>"""

    msg = Message(subject=subject, recipients=[manager.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] In-progress email sent to %s for task #%d',
                            manager.email, task.id)


# ──────────────────────────────────────────────────────────────
#  6.  Deadline reminder email  →  sent to employee
# ──────────────────────────────────────────────────────────────
def send_deadline_reminder_email(employee, task, days_remaining):
    """Send an urgent reminder when a task deadline is approaching."""
    if not _mail_configured():
        current_app.logger.warning(
            '[Mailer] MAIL_USERNAME not configured – skipping deadline reminder.')
        return

    base_url = current_app.config.get('APP_BASE_URL', 'http://localhost:5000')
    task_link = f"{base_url}/employee/tasks/{task.id}"
    deadline_str = task.deadline.strftime('%B %d, %Y') if task.deadline else 'N/A'

    subject = f"Deadline Tomorrow: {task.title}"
    html_body = f"""<!DOCTYPE html><html><head><meta charset="utf-8"></head><body style="font-family:Arial,sans-serif;background:#f4f6f9;margin:0;padding:0;">
<div style="max-width:600px;margin:30px auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.08);">
  <div style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;padding:28px 32px;">
    <h1 style="margin:0;font-size:22px;">⚠️ Deadline Approaching!</h1>
  </div>
  <div style="padding:28px 32px;color:#333;line-height:1.7;">
    <h2 style="color:#ef4444;font-size:18px;margin-top:0;">Urgent Reminder, {employee.name}!</h2>
    <p>Your task deadline is <strong>tomorrow</strong>. Please update the status or complete the task as soon as possible.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Task</td><td style="padding:10px 14px;border-bottom:1px solid #eee;"><strong>{task.title}</strong></td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Deadline</td><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:700;color:#ef4444;">{deadline_str}</td></tr>
      <tr><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:600;color:#555;width:40%;">Days Remaining</td><td style="padding:10px 14px;border-bottom:1px solid #eee;font-weight:700;color:#ef4444;">{days_remaining}</td></tr>
    </table>
    <a href="{task_link}" style="display:inline-block;padding:14px 28px;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff!important;text-decoration:none;border-radius:8px;font-weight:600;margin-top:18px;">Update Task Status →</a>
  </div>
  <div style="background:#f9fafb;padding:20px 32px;text-align:center;color:#999;font-size:12px;border-top:1px solid #eee;">
    <p>AgileAI Team</p><p>This is an automated notification. Please do not reply.</p>
  </div>
</div></body></html>"""

    msg = Message(subject=subject, recipients=[employee.email], html=html_body)
    mail.send(msg)
    current_app.logger.info('[Mailer] Deadline reminder sent to %s for task #%d',
                            employee.email, task.id)


# ──────────────────────────────────────────────────────────────
#  Scheduled job: check deadlines and send reminders
# ──────────────────────────────────────────────────────────────
def check_and_send_deadline_reminders(app):
    """Query in-progress tasks due tomorrow and email each assignee.

    Must be called with the Flask app so we can push an app context.
    """
    import logging
    _logger = logging.getLogger(__name__)

    with app.app_context():
        from app.models import Task, User
        from datetime import datetime, timedelta

        tomorrow = (datetime.utcnow() + timedelta(days=1)).date()

        tasks = Task.query.filter(
            Task.status == 'in_progress',
            Task.deadline.isnot(None),
        ).all()

        for task in tasks:
            if task.deadline.date() == tomorrow:
                employee = User.query.get(task.assigned_to)
                if not employee:
                    continue
                try:
                    send_deadline_reminder_email(employee, task, days_remaining=1)
                except Exception as e:
                    _logger.error('Deadline reminder failed for task #%d: %s',
                                  task.id, e)

from flask import Flask, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_mail import Mail

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()

login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'


def create_app(config_class='config.Config'):
    import os
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    app = Flask(
        __name__,
        template_folder=os.path.join(base_dir, 'templates'),
        static_folder=os.path.join(base_dir, 'static'),
    )
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # ---- Register blueprints ----
    from app.auth.routes import auth_bp
    from app.manager.routes import manager_bp
    from app.employees.routes import employee_bp
    from app.analytics.routes import analytics_bp
    from app.tasks.routes import tasks_bp, emp_tasks_bp

    app.register_blueprint(auth_bp)        # /auth
    app.register_blueprint(manager_bp)     # /manager
    app.register_blueprint(employee_bp)    # /employee
    app.register_blueprint(analytics_bp)   # /analytics
    app.register_blueprint(tasks_bp)       # /manager/tasks
    app.register_blueprint(emp_tasks_bp)   # /employee/tasks

    # ---- Root route ----
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            if current_user.role == 'manager':
                return redirect(url_for('manager.dashboard'))
            return redirect(url_for('employee.dashboard'))
        return redirect(url_for('auth.login'))

    # ---- Custom error pages ----
    @app.errorhandler(403)
    def forbidden(e):
        from flask import render_template
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def page_not_found(e):
        from flask import render_template
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        from flask import render_template
        return render_template('errors/500.html'), 500

    # ---- Deadline reminder scheduler (APScheduler) ----
    import os
    if not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from app.notifications.mailer import check_and_send_deadline_reminders

            scheduler = BackgroundScheduler()
            scheduler.add_job(
                func=check_and_send_deadline_reminders,
                args=[app],
                trigger='cron',
                hour=9,
                minute=0,
                id='deadline_reminders',
                replace_existing=True,
            )
            scheduler.start()
            app.logger.info('[Scheduler] Deadline reminder job registered (daily 9:00 AM)')
        except Exception as e:
            app.logger.error('[Scheduler] Failed to start: %s', e)

    return app

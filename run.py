from app import create_app, db

app = create_app()

if __name__ == '__main__':
    with app.app_context():
        from app.models import User, Company, EmployeeProfile, Task, Performance

        # Create any brand-new tables
        db.create_all()

        # ── Lightweight migration: add columns that may be missing ──
        # db.create_all() does NOT alter existing tables, so we add new
        # columns manually via raw SQL when they are absent.
        import sqlalchemy
        inspector = sqlalchemy.inspect(db.engine)
        task_columns = [col['name'] for col in inspector.get_columns('task')]

        if 'assigned_at' not in task_columns:
            with db.engine.connect() as conn:
                conn.execute(sqlalchemy.text(
                    'ALTER TABLE task ADD COLUMN assigned_at DATETIME'
                ))
                conn.commit()
            print('[migration] Added "assigned_at" column to task table.')

    app.run(debug=True)

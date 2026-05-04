from app import db
from datetime import datetime
from flask_login import UserMixin

class Company(db.Model):
    __tablename__ = 'company'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class User(UserMixin, db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False) # manager/employee
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class EmployeeProfile(db.Model):
    __tablename__ = 'employee_profile'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    skills = db.Column(db.JSON)
    experience_years = db.Column(db.Float, default=0.0)
    preferred_domain = db.Column(db.String(64))
    performance_score = db.Column(db.Float, default=0.0)
    avg_completion_time = db.Column(db.Float, default=0.0)
    bug_rate = db.Column(db.Float, default=0.0)
    current_workload = db.Column(db.Integer, default=0)

class Task(db.Model):
    __tablename__ = 'task'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    required_skills = db.Column(db.JSON)
    difficulty = db.Column(db.String(20)) # easy/medium/hard
    deadline = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending') # pending/in_progress/completed
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'))
    predicted_time = db.Column(db.Float)
    actual_time = db.Column(db.Float)
    assigned_at = db.Column(db.DateTime)        # set when task is assigned to employee
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

class Performance(db.Model):
    __tablename__ = 'performance'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee_profile.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('task.id'), nullable=False)
    actual_time = db.Column(db.Float)
    predicted_time = db.Column(db.Float)
    bugs_found = db.Column(db.Integer, default=0)
    efficiency_score = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'agile_ai.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ── Flask-Mail Configuration ─────────────────────────────────────
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'dhiraj130606@gmail.com')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', 'pxxstnntblirbkxg')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'AgileAI <dhiraj130606@gmail.com>')

    # ── Application Base URL (used in email links) ───────────────────
    APP_BASE_URL = os.environ.get('APP_BASE_URL') or 'http://localhost:5000'

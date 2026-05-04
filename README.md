# AgileAI — Intelligent Agile Project Management System

> An AI-powered task management platform that uses machine learning to recommend the best employee for every task, predict completion times, and assess bug risk — all in a beautiful, role-based dashboard.

---

## ✨ Features

| Module | Description |
|--------|-------------|
| **Role-Based Access** | Managers and Employees get separate dashboards, routes, and permissions |
| **AI Task Assignment** | ML-powered employee ranking with confidence scores, skill matching, bug risk, and time prediction |
| **Analytics Dashboard** | Company-wide KPIs, performance leaderboards, workload distribution, and Chart.js visualisations |
| **Email Notifications** | Automated HTML emails on task assignment and completion (Gmail SMTP) |
| **Employee Profiles** | Skill sets, experience, domain preferences, and live performance scores |
| **Task Lifecycle** | Create → Assign → In Progress → Complete, with full audit trail |

---

## 📋 Prerequisites

| Requirement | Version |
|-------------|---------|
| Python | 3.9 or higher |
| pip | latest recommended |
| Git | any recent version |

---

## 🚀 Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/agile_ai.git
cd agile_ai
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

**Activate the environment:**

| OS | Command |
|----|---------|
| macOS / Linux | `source venv/bin/activate` |
| Windows (CMD) | `venv\Scripts\activate` |
| Windows (PowerShell) | `venv\Scripts\Activate.ps1` |

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Generate Training Data

```bash
python app/ml/data_generator.py
```

This creates `app/ml/training_data.csv` with 500 synthetic employee–task pair records.

### 5. Train the ML Models

```bash
python app/ml/engine.py
```

This trains three scikit-learn models and saves them to `app/ml/models/`:

| Model | Algorithm | Target |
|-------|-----------|--------|
| Assignment Classifier | RandomForestClassifier | Recommended employee (0/1) |
| Time Predictor | GradientBoostingRegressor | Predicted completion days |
| Bug Risk Classifier | LogisticRegression | Bug probability (0/1) |

### 6. Start the Flask Server

```bash
python run.py
```

### 7. Open the Application

Navigate to **[http://localhost:5000](http://localhost:5000)** in your browser.

---

## 👤 Getting Started (First-Time Users)

### Step 1 — Register as a Manager

1. Go to **Register** → select **Manager** role
2. Choose **"Create a new company"** and enter your company name
3. Submit and log in

### Step 2 — Register Employees

1. Open a new browser / incognito window
2. Go to **Register** → select **Employee** role
3. Choose **"Join existing company"** and enter the exact company name
4. Submit and log in
5. Fill out the **Employee Profile** (skills, experience, domain)

### Step 3 — Create and Assign Tasks

1. Log in as the Manager
2. Navigate to **Tasks → New Task**
3. After creating a task, the **AI Recommendation** page will rank your employees
4. Click **Assign Task** to assign the top-recommended employee

---

## 📧 Email Configuration (Gmail SMTP)

The app sends email notifications when tasks are assigned and completed. To enable this:

### 1. Generate a Gmail App Password

1. Go to [Google Account Security](https://myaccount.google.com/security)
2. Enable **2-Step Verification** if not already active
3. Navigate to **App passwords** (search "App passwords" in account settings)
4. Generate a new app password for "Mail"
5. Copy the 16-character password

### 2. Update `config.py`

Open `config.py` and replace the placeholder values:

```python
MAIL_USERNAME = 'your-actual-email@gmail.com'
MAIL_PASSWORD = 'your-16-char-app-password'
MAIL_DEFAULT_SENDER = 'AgileAI <your-actual-email@gmail.com>'
```

> **Note:** If `MAIL_USERNAME` is left as `'your-email@gmail.com'` (the default), the app will skip sending emails silently — it will still work, just without email notifications.

Alternatively, set environment variables:

```bash
export MAIL_USERNAME="your-email@gmail.com"
export MAIL_PASSWORD="your-app-password"
export MAIL_DEFAULT_SENDER="AgileAI <your-email@gmail.com>"
```

---

## 📁 Folder Structure

```
agile_ai/
├── run.py                          # Application entry point
├── config.py                       # Flask / Mail / DB configuration
├── requirements.txt                # Python dependencies
├── README.md                       # This file
│
├── app/
│   ├── __init__.py                 # App factory (create_app)
│   ├── models.py                   # SQLAlchemy models (User, Company, Task, etc.)
│   ├── utils.py                    # Role decorators (manager_required, employee_required)
│   │
│   ├── auth/
│   │   ├── __init__.py
│   │   └── routes.py               # Login, Register, Logout
│   │
│   ├── manager/
│   │   ├── __init__.py
│   │   └── routes.py               # Manager dashboard, employee list
│   │
│   ├── employees/
│   │   ├── __init__.py
│   │   └── routes.py               # Employee dashboard, profile
│   │
│   ├── tasks/
│   │   ├── __init__.py
│   │   └── routes.py               # Task CRUD, assign, recommend, status updates
│   │
│   ├── analytics/
│   │   ├── __init__.py
│   │   └── routes.py               # Analytics dashboard (KPIs, charts)
│   │
│   ├── notifications/
│   │   ├── __init__.py
│   │   └── mailer.py               # Email templates (assignment, completion)
│   │
│   └── ml/
│       ├── __init__.py             # ML singleton (auto-loads / auto-trains)
│       ├── engine.py               # MLEngine class (train, predict, recommend)
│       ├── data_generator.py       # Synthetic training data generator
│       ├── training_data.csv       # Generated training CSV
│       └── models/                 # Persisted .pkl model files
│           ├── assignment_model.pkl
│           ├── time_model.pkl
│           └── bug_model.pkl
│
├── templates/
│   ├── base.html                   # Layout (navbar, flash messages, Bootstrap 5)
│   ├── auth/
│   │   ├── login.html
│   │   └── register.html
│   ├── manager/
│   │   ├── dashboard.html
│   │   ├── employees.html
│   │   ├── tasks_list.html
│   │   ├── task_create.html
│   │   ├── task_detail.html
│   │   └── recommend.html          # AI recommendation cards
│   ├── employee/
│   │   ├── dashboard.html
│   │   ├── profile.html
│   │   ├── tasks_list.html
│   │   └── task_detail.html
│   ├── analytics/
│   │   └── dashboard.html          # Chart.js analytics
│   └── errors/
│       ├── 403.html                # Forbidden
│       ├── 404.html                # Not Found
│       └── 500.html                # Internal Server Error
│
└── static/
    ├── css/
    └── js/
```

---

## 🗑️ Resetting the Database

If you need to start fresh (wipe all users, tasks, and performance data):

1. **Stop** the Flask server (`Ctrl+C`)
2. **Delete** the database file:
   ```bash
   # macOS / Linux
   rm agile_ai.db

   # Windows
   del agile_ai.db
   ```
3. **Re-run** the server — a new, empty database will be created automatically:
   ```bash
   python run.py
   ```

> **Note:** You will need to re-register users and reassign tasks after a reset. ML models are **not** affected (they live in `app/ml/models/`).

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Flask, Flask-Login, Flask-Mail, Flask-SQLAlchemy |
| Database | SQLite (via SQLAlchemy) |
| ML / AI | scikit-learn (RandomForest, GBR, LogisticRegression) |
| Frontend | Bootstrap 5, Bootstrap Icons, Chart.js |
| Data | pandas, NumPy |

---

## 📝 License

This project is developed for academic / educational purposes (Software Engineering coursework).

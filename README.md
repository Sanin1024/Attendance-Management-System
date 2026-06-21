# Smart Attendance Manager

Smart Attendance Manager is a production-ready, full-stack web application designed to track, audit, and analyze student class attendance. It is built using Flask, SQLAlchemy, MySQL, and vanilla web technologies (HTML5, CSS3, JS, and Chart.js).

## Key Features

1. **Authentication & RBAC**: JWT access (15 minutes) and refresh (7 days) tokens stored in `httpOnly` secure cookies. Global CSRF protection using `flask-wtf`.
2. **Attendance Management**: Mark and edit attendance with timetable slot validation (±30 minute grace window).
3. **Transactional Bulk Upload**: Bulk CSV import containing roll numbers, dates, and statuses wrapped in database transactions (all-or-nothing rollback). Enforces 2MB size limit and 500 rows limit.
4. **Calculations**: Attendance percentage calculated dynamically using the formula: `PRESENT / (TOTAL - LEAVE) * 100` (excluding excused leaves from total denominator).
5. **Mathematical Predictions**: Computes at-risk students based on remaining classes in the semester and flags unrecoverable students.
6. **Excel & PDF Exports**: Downloadable class sheets compiled dynamically (using `openpyxl` and `ReportLab`) with frozen headers, auto-fitting column widths, and color-coded warnings.
7. **Immutable Audit Trail**: Database writes (creates, updates, soft-deletes, logins, and exports) are logged with client IP, description, old value, and new value.
8. **Automated Alert System**: Background cron job configured using APScheduler running daily at 8:00 AM to send low-attendance HTML warnings to students under 75%.

---

## Directory Structure

```text
attendance_manager/
├── app/
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py           # User, OTPToken
│   │   ├── student.py        # Student, Department, StudentSubject
│   │   ├── subject.py        # Subject, TeacherSubject, Timetable
│   │   ├── attendance.py     # Attendance
│   │   └── audit_log.py      # AuditLog
│   ├── routes/
│   │   ├── auth.py           # Login, logout, refresh, forgot/reset password
│   │   ├── admin.py          # Manage users, departments, subjects, audit-logs
│   │   ├── teacher.py        # Mark attendance, bulk CSV, exports, predictions
│   │   └── student.py        # View own attendance, personal Excel export
│   ├── services/
│   │   ├── attendance_service.py # calculations and transactional imports
│   │   ├── report_service.py     # openpyxl & ReportLab generations
│   │   ├── alert_service.py      # Flask-Mail daily alerts
│   │   └── prediction_service.py # target math computations
│   ├── utils/
│   │   ├── decorators.py     # Role required and JWT checks
│   │   ├── validators.py     # Input and CSV validations
│   │   └── audit.py          # Database logging helper
│   ├── scheduler/
│   │   └── jobs.py           # Background cron tasks
│   ├── static/
│   │   ├── css/
│   │   │   └── style.css     # Premium glassmorphic styling
│   │   └── js/
│   │       ├── dashboard.js  # Base dashboard controller
│   │       ├── attendance.js # marking attendance and reports
│   │       └── charts.js     # Chart.js visualization loader
│   ├── templates/            # HTML structural pages
│   │   ├── base.html
│   │   ├── login.html
│   │   ├── admin/
│   │   │   ├── dashboard.html
│   │   │   ├── users.html
│   │   │   └── subjects.html
│   │   ├── teacher/
│   │   │   ├── dashboard.html
│   │   │   ├── mark.html
│   │   │   └── reports.html
│   │   └── student/
│   │       └── dashboard.html
│   ├── config.py             # App configurations
│   └── extensions.py         # SQLAlchemy, JWT, Mail, Bcrypt, Scheduler instantiations
├── migrations/
│   └── init.sql              # Database DDL structure + base seeds
├── tests/
│   ├── conftest.py           # Pytest sqlite database configurations
│   ├── test_auth.py          # Authentication & CSRF tests
│   ├── test_attendance.py    # Attendance marking & CSV tests
│   └── test_reports.py       # Exporters and predictions tests
├── .env.example              # Env configuration templates
├── Dockerfile                # Image compilation steps
├── docker-compose.yml        # Multi-container orchestration
├── docker-compose.dev.yml    # Development MySQL container
├── requirements.txt          # Python package pins
├── run.py                    # Local server entry point
└── seeds.py                  # Database python seeder
```

---

## Environment Variables Configuration

Copy `.env.example` to `.env` and configure keys:

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `FLASK_ENV` | Application environment mode | `development` or `production` |
| `SECRET_KEY` | Key for session signing | `dev-secret-key-change-me` |
| `JWT_SECRET_KEY` | Key for JWT cookie verification | `dev-jwt-secret-key-change-me` |
| `DATABASE_URL` | MySQL Connection String | `mysql+pymysql://root:rootpassword@localhost:3306/attendance_db` |
| `MAIL_SERVER` | SMTP host server | `smtp.gmail.com` |
| `MAIL_PORT` | SMTP port | `587` |
| `MAIL_USE_TLS` | Enable TLS security for mail | `True` |
| `MAIL_USERNAME` | SMTP account email | `college.attendance.system@gmail.com` |
| `MAIL_PASSWORD` | SMTP account app password | `your-app-password-here` |
| `ATTENDANCE_THRESHOLD`| Target attendance percentage | `75.0` |

---

## Getting Started

### Local Development (using virtual environment)

1. **Start MySQL Database**:
   Spin up the local development database service using Docker:
   ```bash
   docker-compose -f docker-compose.dev.yml up -d
   ```
   *Note: This will spin up MySQL and automatically initialize the database schema and default seeds using `migrations/init.sql`.*

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run python database seeding script (optional)**:
   If you want to clear the DB and generate 30 days of randomized daily attendance data:
   ```bash
   python seeds.py
   ```

4. **Launch Application**:
   ```bash
   python run.py
   ```
   Open `http://localhost:5000` in your web browser.

### Docker Deployment

To spin up the entire application (Flask + MySQL) in a production-ready containerized environment:

```bash
docker-compose up -d --build
```

After the application is built and running, execute the seeding script to populate the database with complete seed data:
```bash
docker-compose exec web python seeds_full.py
```

Access:
- Web App: `http://localhost:5000`
- Swagger UI Documentation: `http://localhost:5000/api/docs`

---

## Production Scheduler Architecture

Scheduled jobs are intentionally separated from web request workers.

- The `web` service runs Gunicorn and does not start APScheduler by default.
- The `scheduler` service runs `python -m app.scheduler.runner` as a dedicated process.
- Gunicorn can run multiple workers via `GUNICORN_WORKERS` without creating duplicate in-process schedulers.
- APScheduler still uses a persistent MySQL jobstore (`SQLAlchemyJobStore`) with `coalesce=True` and `max_instances=1` for job state and single-process overlap control.

Only run one instance of the `scheduler` service unless a distributed scheduler lock is added.

---

## API Documentation Overview

All API endpoints are prefixed with `/api/v1/` and require cookie-based JWT authentication unless specified.

### Authentication (`/api/v1/auth`)
* `POST /auth/login` (Public) - Authenticates credentials, returns JWT cookies and CSRF token.
* `POST /auth/logout` - Clears tokens.
* `POST /auth/refresh` - Issues new access token using refresh token.
* `POST /auth/forgot-password` (Public) - Generates password reset OTP.
* `POST /auth/reset-password` (Public) - Validates OTP and updates password.

### Admin Dashboard (`/api/v1/admin`)
* `GET /admin/dashboard-stats` - Counter stats card numbers.
* `GET /admin/users` (Paginated) - Lists registered users.
* `POST /admin/users` - Creates user (including student registry).
* `PUT /admin/users/<id>` - Updates user details.
* `DELETE /admin/users/<id>` - Soft-deactivates user profile.
* `GET /admin/departments` - Lists departments.
* `POST /admin/departments` - Creates department.
* `GET /admin/subjects` - Lists registered subjects.
* `POST /admin/subjects` - Creates subject (and assigns teacher).
* `GET /admin/audit-logs` (Paginated) - Immutable action logs list.

### Teacher Portal (`/api/v1/teacher`)
* `GET /teacher/subjects` - Subjects assigned to current teacher.
* `GET /teacher/students/<subject_id>` - Roster of students registered for the course.
* `POST /teacher/attendance` - Marks grid attendance.
* `PUT /teacher/attendance/<id>` - Edits single record.
* `POST /teacher/attendance/bulk` - Uploads bulk CSV files (size <= 2MB, rows <= 500).
* `GET /teacher/report/<subject_id>` - Class percentage breakdown list.
* `GET /teacher/report/<subject_id>/export` - Downloads Excel sheet.
* `GET /teacher/report/<subject_id>/pdf` - Downloads ReportLab PDF.
* `GET /teacher/prediction/<subject_id>` - List of at-risk students.
* `GET /teacher/dashboard` - Stats aggregated for Chart.js.

### Student Portal (`/api/v1/student`)
* `GET /student/dashboard` - Visual subject card lists with progress bars and needed calculations.
* `GET /student/attendance/export` - Downloads personal attendance summary.

---

## Known Limitations

* **Single Worker Requirement**: Gunicorn must be configured to run with a single worker (`-w 1`) when running in-process APScheduler cron jobs. Running multiple workers causes duplicate task execution conflicts since the scheduler runs in-process. In production, to scale workers, disable the in-process scheduler and run it in a separate service.

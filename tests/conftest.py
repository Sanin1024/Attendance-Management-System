import pytest
import os
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*utcnow.*")
from datetime import time
from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.student import Department, Student, StudentSubject
from app.models.subject import Subject, TeacherSubject, Timetable

class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    JWT_SECRET_KEY = 'test-jwt-secret'
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL', 'sqlite:///:memory:')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    JWT_TOKEN_LOCATION = ['cookies', 'headers'] # allow headers in tests for convenience
    JWT_COOKIE_SECURE = False
    JWT_COOKIE_CSRF_PROTECT = False
    JWT_ACCESS_COOKIE_NAME = 'access_token'
    JWT_REFRESH_COOKIE_NAME = 'refresh_token'
    JWT_COOKIE_HTTPONLY = True
    
    MAIL_SERVER = 'localhost'
    MAIL_PORT = 8587
    MAIL_USE_TLS = False
    MAIL_USERNAME = 'test@college.com'
    MAIL_PASSWORD = 'password'
    MAIL_DEFAULT_SENDER = ('Test Support', 'test@college.com')
    
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    ATTENDANCE_THRESHOLD = 75.0
    WTF_CSRF_ENABLED = False # Disable CSRF validation in standard JWT tests, but we'll re-enable it explicitly to test CSRF
    ENABLE_SCHEDULER = False

@pytest.fixture(scope='function')
def app():
    app = create_app(TestConfig)
    
    with app.app_context():
        db.create_all()
        # Seed test database with a minimal set of users, subjects, etc.
        seed_test_db()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture(scope='function')
def client(app):
    return app.test_client()

def seed_test_db():
    # 1. Department
    dept = Department(name="Computer Science")
    db.session.add(dept)
    db.session.flush()

    # 2. Users
    admin = User(name="Test Admin", email="admin@test.com", role="admin")
    admin.set_password("password123")
    
    teacher = User(name="Test Teacher", email="teacher@test.com", role="teacher", dept_id=dept.dept_id)
    teacher.set_password("password123")
    
    student_user = User(name="Test Student", email="student@test.com", role="student", dept_id=dept.dept_id)
    student_user.set_password("password123")
    
    db.session.add_all([admin, teacher, student_user])
    db.session.flush()

    # 3. Student details
    student = Student(user_id=student_user.user_id, roll_number="CSE001", semester=3)
    db.session.add(student)
    db.session.flush()

    # 4. Subjects
    subject = Subject(subject_code="CS-101", subject_name="Intro to Programming", dept_id=dept.dept_id, semester=3, total_weeks=16)
    db.session.add(subject)
    db.session.flush()

    # 5. Teacher Assignment
    ts = TeacherSubject(teacher_id=teacher.user_id, subject_id=subject.subject_id)
    db.session.add(ts)

    # 6. Student Registration
    ss = StudentSubject(student_id=student.student_id, subject_id=subject.subject_id)
    db.session.add(ss)

    # 7. Timetable
    tt = Timetable(subject_id=subject.subject_id, day_of_week="Mon", start_time=time(9, 0), end_time=time(10, 0))
    db.session.add(tt)
    
    db.session.commit()

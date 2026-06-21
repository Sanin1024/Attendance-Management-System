import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'super-secret-dev-key')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'jwt-secret-dev-key')
    
    # Database configuration - MySQL only (using PyMySQL)
    # Default local dev values:
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'rootpassword')
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_PORT = os.environ.get('DB_PORT', '3306')
    DB_NAME = os.environ.get('DB_NAME', 'attendance_db')
    
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL', 
        f"sqlite:///{os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'attendance.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JWT Settings
    JWT_TOKEN_LOCATION = ['cookies']
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)
    JWT_COOKIE_SECURE = os.environ.get('JWT_COOKIE_SECURE', 'False').lower() in ['true', 'on', '1']
    JWT_COOKIE_CSRF_PROTECT = False  # We handle CSRF manually via Flask-WTF or custom middleware as requested
    JWT_ACCESS_COOKIE_NAME = 'access_token'
    JWT_REFRESH_COOKIE_NAME = 'refresh_token'
    JWT_COOKIE_HTTPONLY = True
    JWT_COOKIE_SAMESITE = os.environ.get('JWT_COOKIE_SAMESITE', 'Strict')

    # Flask-Mail configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', 'college.attendance.system@gmail.com')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', 'fake-password')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', ('Smart Attendance Support', 'college.attendance.system@gmail.com'))

    # Upload configuration
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2MB

    # Attendance Config
    ATTENDANCE_THRESHOLD = 75.0
    TIMEZONE = os.environ.get('TIMEZONE', 'Asia/Kolkata')
    ENABLE_SCHEDULER = os.environ.get('ENABLE_SCHEDULER', 'False').lower() in ['true', 'on', '1']

    # Rate limiting — disabled by default in local development; enable in production via env var
    RATELIMIT_ENABLED = os.environ.get('RATELIMIT_ENABLED', 'False').lower() in ['true', 'on', '1']

    # Password reset OTP abuse protection
    OTP_EXPIRY_MINUTES = int(os.environ.get('OTP_EXPIRY_MINUTES', 10))
    OTP_REQUEST_COOLDOWN_SECONDS = int(os.environ.get('OTP_REQUEST_COOLDOWN_SECONDS', 120))
    OTP_MAX_REQUESTS_PER_ACCOUNT_HOUR = int(os.environ.get('OTP_MAX_REQUESTS_PER_ACCOUNT_HOUR', 3))
    OTP_MAX_REQUESTS_PER_IP_HOUR = int(os.environ.get('OTP_MAX_REQUESTS_PER_IP_HOUR', 10))

    # Flasgger Swagger configuration
    SWAGGER = {
        'title': 'Smart Attendance Manager API Documentation',
        'uiversion': 3,
        'base_url': '/api/v1',
        'specs_route': '/api/docs'
    }

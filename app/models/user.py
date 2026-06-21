from datetime import datetime
from app.extensions import db, bcrypt

class User(db.Model):
    __tablename__ = 'users'

    user_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum('admin', 'teacher', 'student', name='user_roles'), nullable=False)
    dept_id = db.Column(db.Integer, db.ForeignKey('departments.dept_id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    session_version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __init__(self, name: str, email: str, password_hash: str, role: str,
                 dept_id: int = None, is_active: bool = True, session_version: int = 1):
        self.name = name
        self.email = email
        self.password_hash = password_hash
        self.role = role
        self.dept_id = dept_id
        self.is_active = is_active
        self.session_version = session_version

    # Relationships
    department = db.relationship('Department', back_populates='users', foreign_keys=[dept_id])
    student_profile = db.relationship('Student', back_populates='user', uselist=False)
    otp_tokens = db.relationship('OTPToken', back_populates='user', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        if self.session_version is None:
            self.session_version = 1
        else:
            self.session_version += 1

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'user_id': self.user_id,
            'name': self.name,
            'email': self.email,
            'role': self.role,
            'dept_id': self.dept_id,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class OTPToken(db.Model):
    __tablename__ = 'otp_tokens'

    token_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    otp_code = db.Column(db.String(10), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    failed_attempts = db.Column(db.Integer, default=0, nullable=False)

    # Relationships
    user = db.relationship('User', back_populates='otp_tokens')

    def __init__(self, user_id: int, otp_code: str, expires_at, used: bool = False, failed_attempts: int = 0):
        self.user_id = user_id
        self.otp_code = otp_code
        self.expires_at = expires_at
        self.used = used
        self.failed_attempts = failed_attempts


class TokenBlocklist(db.Model):
    __tablename__ = 'token_blocklist'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    jti = db.Column(db.String(36), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def __init__(self, jti: str):
        self.jti = jti

from datetime import datetime
from app.extensions import db

class Department(db.Model):
    __tablename__ = 'departments'

    dept_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    users = db.relationship('User', back_populates='department', foreign_keys='[User.dept_id]')
    subjects = db.relationship('Subject', back_populates='department')

    def __init__(self, name: str, is_active: bool = True):
        self.name = name
        self.is_active = is_active

    def to_dict(self):
        return {
            'dept_id': self.dept_id,
            'name': self.name,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Student(db.Model):
    __tablename__ = 'students'

    student_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), unique=True, nullable=False)
    roll_number = db.Column(db.String(20), unique=True, nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    # Relationships
    user = db.relationship('User', back_populates='student_profile')
    attendance = db.relationship('Attendance', back_populates='student', cascade='all, delete-orphan')
    registered_subjects = db.relationship('StudentSubject', back_populates='student', cascade='all, delete-orphan')

    def __init__(self, user_id: int, roll_number: str, semester: int, is_active: bool = True):
        self.user_id = user_id
        self.roll_number = roll_number
        self.semester = semester
        self.is_active = is_active

    def to_dict(self):
        return {
            'student_id': self.student_id,
            'user_id': self.user_id,
            'name': self.user.name if self.user else None,
            'email': self.user.email if self.user else None,
            'roll_number': self.roll_number,
            'semester': self.semester,
            'dept_id': self.user.dept_id if self.user else None,
            'department_name': self.user.department.name if self.user and self.user.department else None,
            'is_active': self.is_active
        }


class StudentSubject(db.Model):
    __tablename__ = 'student_subjects'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.subject_id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    # Uniqueness constraint
    __table_args__ = (
        db.UniqueConstraint('student_id', 'subject_id', name='unique_student_subject'),
    )

    # Relationships
    student = db.relationship('Student', back_populates='registered_subjects')
    subject = db.relationship('Subject', back_populates='registered_students')

    def __init__(self, student_id: int, subject_id: int, is_active: bool = True):
        self.student_id = student_id
        self.subject_id = subject_id
        self.is_active = is_active

from datetime import datetime
from app.extensions import db

class Attendance(db.Model):
    __tablename__ = 'attendance'

    attendance_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.student_id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.subject_id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('timetable.slot_id'), nullable=True)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum('PRESENT', 'ABSENT', 'LEAVE', name='attendance_status'), nullable=False, default='ABSENT')
    marked_by = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    marked_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Unique Constraint and Indexes
    __table_args__ = (
        db.UniqueConstraint('student_id', 'subject_id', 'date', name='unique_attendance'),
        db.Index('idx_subject_date', 'subject_id', 'date'),
    )

    # Relationships
    student = db.relationship('Student', back_populates='attendance')
    subject = db.relationship('Subject', back_populates='attendance_records')
    timetable_slot = db.relationship('Timetable')
    marker = db.relationship('User', foreign_keys=[marked_by])

    def __init__(self, student_id: int, subject_id: int, date, marked_by: int,
                 status: str = 'ABSENT', slot_id: int = None):
        self.student_id = student_id
        self.subject_id = subject_id
        self.date = date
        self.marked_by = marked_by
        self.status = status
        self.slot_id = slot_id

    def to_dict(self):
        return {
            'attendance_id': self.attendance_id,
            'student_id': self.student_id,
            'student_name': self.student.user.name if self.student and self.student.user else None,
            'roll_number': self.student.roll_number if self.student else None,
            'subject_id': self.subject_id,
            'subject_name': self.subject.subject_name if self.subject else None,
            'slot_id': self.slot_id,
            'date': self.date.isoformat() if self.date else None,
            'status': self.status,
            'marked_by': self.marked_by,
            'marked_by_name': self.marker.name if self.marker else None,
            'marked_at': self.marked_at.isoformat() if self.marked_at else None
        }

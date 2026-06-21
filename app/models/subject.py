from app.extensions import db

class Subject(db.Model):
    __tablename__ = 'subjects'

    subject_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    subject_code = db.Column(db.String(20), unique=True, nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    dept_id = db.Column(db.Integer, db.ForeignKey('departments.dept_id'), nullable=True)
    semester = db.Column(db.Integer, nullable=True)
    total_weeks = db.Column(db.Integer, default=16)
    is_active = db.Column(db.Boolean, default=True)

    __table_args__ = (
        db.CheckConstraint('semester IS NULL OR semester BETWEEN 1 AND 8', name='ck_subject_semester_range'),
    )

    # Relationships
    department = db.relationship('Department', back_populates='subjects')
    timetable_slots = db.relationship('Timetable', back_populates='subject', cascade='all, delete-orphan')
    attendance_records = db.relationship('Attendance', back_populates='subject', cascade='all, delete-orphan')
    assigned_teachers = db.relationship('TeacherSubject', back_populates='subject', cascade='all, delete-orphan')
    registered_students = db.relationship('StudentSubject', back_populates='subject', cascade='all, delete-orphan')

    @staticmethod
    def semester_group_for(semester):
        if semester is None:
            return None
        try:
            semester = int(semester)
        except (TypeError, ValueError):
            return None
        if semester in (1, 2):
            return 'common'
        if 3 <= semester <= 8:
            return 'advanced'
        return None

    @property
    def semester_group(self):
        return Subject.semester_group_for(self.semester)

    @property
    def semester_group_label(self):
        group = self.semester_group
        if group == 'common':
            return 'Semester 1-2'
        if group == 'advanced':
            return 'Semester 3-8'
        return 'N/A'

    def __init__(self, subject_code: str, subject_name: str, dept_id: int = None,
                 semester: int = None, total_weeks: int = 16, is_active: bool = True):
        self.subject_code = subject_code
        self.subject_name = subject_name
        self.dept_id = dept_id
        self.semester = semester
        self.total_weeks = total_weeks
        self.is_active = is_active

    def to_dict(self):
        return {
            'subject_id': self.subject_id,
            'subject_code': self.subject_code,
            'subject_name': self.subject_name,
            'dept_id': self.dept_id,
            'department_name': self.department.name if self.department else None,
            'semester': self.semester,
            'semester_group': self.semester_group,
            'semester_group_label': self.semester_group_label,
            'total_weeks': self.total_weeks,
            'is_active': self.is_active
        }


class TeacherSubject(db.Model):
    __tablename__ = 'teacher_subjects'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.subject_id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    # Uniqueness constraint
    __table_args__ = (
        db.UniqueConstraint('teacher_id', 'subject_id', name='unique_teacher_subject'),
    )

    # Relationships
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    subject = db.relationship('Subject', back_populates='assigned_teachers')

    def __init__(self, teacher_id: int, subject_id: int, is_active: bool = True):
        self.teacher_id = teacher_id
        self.subject_id = subject_id
        self.is_active = is_active

    @staticmethod
    def _times_overlap(start_time, end_time, other_start_time, other_end_time):
        return start_time < other_end_time and end_time > other_start_time

    @staticmethod
    def validate_teacher_semester_assignment(teacher_id, subject):
        new_group = Subject.semester_group_for(subject.semester)
        if new_group is None:
            return False, 'Subject semester must be between 1 and 8'

        existing_groups = set()
        assignments = TeacherSubject.query.filter_by(
            teacher_id=teacher_id,
            is_active=True
        ).all()

        for assignment in assignments:
            if assignment.subject_id == subject.subject_id:
                continue
            group = Subject.semester_group_for(assignment.subject.semester)
            if group:
                existing_groups.add(group)

        if existing_groups and new_group not in existing_groups:
            if new_group == 'common':
                return False, 'Semester group conflict: this instructor is already assigned to Semester 3-8 subjects. Remove those assignments before assigning Semester 1-2 subjects.'
            return False, 'Semester group conflict: this instructor is already assigned to Semester 1-2 subjects and cannot be assigned to Semester 3-8 subjects.'

        return True, None

    @staticmethod
    def validate_timetable_slot_conflict(subject_id, day_of_week, start_time, end_time, exclude_slot_id=None):
        subject = Subject.query.get(subject_id)
        if not subject:
            return False, 'Subject not found', 404

        overlapping_slots = Timetable.query.filter(
            Timetable.subject_id == subject_id,
            Timetable.day_of_week == day_of_week,
            Timetable.is_active.is_(True)
        )
        if exclude_slot_id:
            overlapping_slots = overlapping_slots.filter(Timetable.slot_id != exclude_slot_id)

        for slot in overlapping_slots.all():
            if TeacherSubject._times_overlap(start_time, end_time, slot.start_time, slot.end_time):
                return False, f'Time conflict: Overlaps with existing slot {slot.start_time.strftime("%H:%M")}-{slot.end_time.strftime("%H:%M")}', 400

        teachers = [
            ts.teacher_id for ts in subject.assigned_teachers
            if ts.is_active and ts.teacher and ts.teacher.is_active
        ]

        for teacher_id in teachers:
            teacher_slots = Timetable.query.join(
                Subject, TeacherSubject.subject_id == Subject.subject_id
            ).filter(
                TeacherSubject.teacher_id == teacher_id,
                TeacherSubject.is_active.is_(True),
                Timetable.day_of_week == day_of_week,
                Timetable.is_active.is_(True)
            )
            if exclude_slot_id:
                teacher_slots = teacher_slots.filter(Timetable.slot_id != exclude_slot_id)

            for slot in teacher_slots.all():
                if TeacherSubject._times_overlap(start_time, end_time, slot.start_time, slot.end_time):
                    return False, f'Teacher conflict: Teacher is already scheduled for subject {slot.subject.subject_name} at this time', 400

        return True, None, 200


class Timetable(db.Model):
    __tablename__ = 'timetable'

    slot_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.subject_id'), nullable=False)
    day_of_week = db.Column(db.Enum('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', name='days_enum'), nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    # Relationships
    subject = db.relationship('Subject', back_populates='timetable_slots')

    def __init__(self, subject_id: int, day_of_week: str, start_time, end_time, is_active: bool = True):
        self.subject_id = subject_id
        self.day_of_week = day_of_week
        self.start_time = start_time
        self.end_time = end_time
        self.is_active = is_active

    def to_dict(self):
        return {
            'slot_id': self.slot_id,
            'subject_id': self.subject_id,
            'subject_name': self.subject.subject_name if self.subject else None,
            'day_of_week': self.day_of_week,
            'start_time': self.start_time.strftime('%H:%M:%S') if self.start_time else None,
            'end_time': self.end_time.strftime('%H:%M:%S') if self.end_time else None,
            'is_active': self.is_active
        }

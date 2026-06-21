import csv
from io import StringIO
from datetime import datetime
from sqlalchemy import case, func
from app.extensions import db
from app.models.student import Student
from app.models.attendance import Attendance
from app.utils.validators import validate_csv_row
from app.utils.audit import log_action

def calculate_attendance_percentage(present: int, total: int, leave: int) -> float:
    """
    Formula: percentage = PRESENT / (TOTAL - LEAVE) * 100
    If TOTAL - LEAVE <= 0, defaults to 100.0.
    """
    denominator = total - leave
    if denominator <= 0:
        return 100.0
    return round((present / denominator) * 100.0, 2)


def _counts_columns():
    return (
        func.count(Attendance.attendance_id).label('total'),
        func.coalesce(func.sum(case((Attendance.status == 'PRESENT', 1), else_=0)), 0).label('present'),
        func.coalesce(func.sum(case((Attendance.status == 'ABSENT', 1), else_=0)), 0).label('absent'),
        func.coalesce(func.sum(case((Attendance.status == 'LEAVE', 1), else_=0)), 0).label('leave'),
    )


def _counts_dict(row):
    if not row:
        return {'total': 0, 'present': 0, 'absent': 0, 'leave': 0}
    return {
        'total': int(row.total or 0),
        'present': int(row.present or 0),
        'absent': int(row.absent or 0),
        'leave': int(row.leave or 0),
    }


def get_overall_attendance_counts():
    row = db.session.query(*_counts_columns()).one()
    return _counts_dict(row)


def get_attendance_counts_by_student():
    rows = db.session.query(
        Attendance.student_id,
        *_counts_columns()
    ).group_by(Attendance.student_id).all()
    return {row.student_id: _counts_dict(row) for row in rows}


def get_attendance_counts_by_student_and_subject():
    rows = db.session.query(
        Attendance.student_id,
        Attendance.subject_id,
        *_counts_columns()
    ).group_by(
        Attendance.student_id,
        Attendance.subject_id
    ).all()
    return {
        (row.student_id, row.subject_id): _counts_dict(row)
        for row in rows
    }


def get_attendance_counts_by_student_for_subject(subject_id: int, start_date=None, end_date=None):
    q = db.session.query(
        Attendance.student_id,
        *_counts_columns()
    ).filter(
        Attendance.subject_id == subject_id
    )
    if start_date:
        q = q.filter(Attendance.date >= start_date)
    if end_date:
        q = q.filter(Attendance.date <= end_date)
    rows = q.group_by(Attendance.student_id).all()
    return {row.student_id: _counts_dict(row) for row in rows}


def get_attendance_counts_by_subject_for_student(student_id: int):
    rows = db.session.query(
        Attendance.subject_id,
        *_counts_columns()
    ).filter(
        Attendance.student_id == student_id
    ).group_by(Attendance.subject_id).all()
    return {row.subject_id: _counts_dict(row) for row in rows}


def get_attendance_counts_for_subject(subject_id: int):
    row = db.session.query(*_counts_columns()).filter(
        Attendance.subject_id == subject_id
    ).one()
    return _counts_dict(row)


def get_attendance_counts_for_subjects(subject_ids):
    if not subject_ids:
        return {}
    rows = db.session.query(
        Attendance.subject_id,
        *_counts_columns()
    ).filter(
        Attendance.subject_id.in_(subject_ids)
    ).group_by(Attendance.subject_id).all()
    return {row.subject_id: _counts_dict(row) for row in rows}


def get_attendance_counts_for_subjects_between(subject_ids, start_date, end_date):
    if not subject_ids:
        return {'total': 0, 'present': 0, 'absent': 0, 'leave': 0}
    row = db.session.query(*_counts_columns()).filter(
        Attendance.subject_id.in_(subject_ids),
        Attendance.date >= start_date,
        Attendance.date < end_date
    ).one()
    return _counts_dict(row)


def process_bulk_attendance_csv(teacher_id: int, subject_id: int, csv_data: str) -> dict:
    """
    Processes a bulk attendance CSV.
    All-or-nothing transaction.
    CSV Columns: roll_number, date (YYYY-MM-DD), status
    """
    f = StringIO(csv_data)
    reader = csv.DictReader(f)
    
    # Check headers
    expected_headers = {'roll_number', 'date', 'status'}
    if not reader.fieldnames or not expected_headers.issubset(set(reader.fieldnames)):
        return {
            'success': False,
            'inserted': 0,
            'updated': 0,
            'errors': [{'row': 0, 'reason': 'Invalid CSV headers. Expected roll_number, date, status'}]
        }

    rows = list(reader)
    if len(rows) > 500:
        return {
            'success': False,
            'inserted': 0,
            'updated': 0,
            'errors': [{'row': 0, 'reason': 'File too large. Exceeds 500 rows limit'}]
        }

    errors = []
    parsed_rows = []

    for idx, row in enumerate(rows, start=1):
        row_err = validate_csv_row(idx, row)
        if row_err:
            errors.append({'row': idx, 'reason': row_err})
            continue

        roll = row['roll_number'].strip()
        date_str = row['date'].strip()
        status = row['status'].strip().upper()

        try:
            date_val = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            errors.append({'row': idx, 'reason': f"Invalid date: '{date_str}'"})
            continue

        parsed_rows.append({
            'row': idx,
            'roll_number': roll,
            'date': date_val,
            'status': status
        })

    roll_numbers = {row['roll_number'] for row in parsed_rows}
    students_by_roll = {}
    if roll_numbers:
        students_by_roll = {
            s.roll_number: s
            for s in Student.query.filter(
                Student.is_active == True,
                Student.roll_number.in_(roll_numbers)
            ).all()
        }

    for row in parsed_rows:
        if row['roll_number'] not in students_by_roll:
            errors.append({'row': row['row'], 'reason': f"Unknown or inactive roll number: '{row['roll_number']}'"})

    if errors:
        return {
            'success': False,
            'inserted': 0,
            'updated': 0,
            'errors': errors
        }

    student_ids = {students_by_roll[row['roll_number']].student_id for row in parsed_rows}
    dates = {row['date'] for row in parsed_rows}
    attendance_lookup = {}
    if student_ids and dates:
        existing_records = Attendance.query.filter(
            Attendance.subject_id == subject_id,
            Attendance.student_id.in_(student_ids),
            Attendance.date.in_(dates)
        ).all()
        attendance_lookup = {
            (att.student_id, att.date): att
            for att in existing_records
        }

    actions = [] # list of dicts: {'type': 'insert'|'update', 'attendance': Attendance_obj, 'old_value': ..., 'new_value': ...}

    for row in parsed_rows:
        student = students_by_roll[row['roll_number']]
        date_val = row['date']
        status = row['status']
        existing = attendance_lookup.get((student.student_id, date_val))

        if existing:
            if existing.status != status:
                actions.append({
                    'type': 'update',
                    'obj': existing,
                    'old_value': existing.status,
                    'new_value': status,
                    'student_id': student.student_id,
                    'roll_number': row['roll_number']
                })
        else:
            new_record = Attendance(
                student_id=student.student_id,
                subject_id=subject_id,
                date=date_val,
                status=status,
                marked_by=teacher_id
            )
            actions.append({
                'type': 'insert',
                'obj': new_record,
                'old_value': None,
                'new_value': status,
                'student_id': student.student_id,
                'roll_number': row['roll_number']
            })

    # Execute all actions
    inserted_count = 0
    updated_count = 0

    try:
        from app.utils.db import transaction
        with transaction():
            for action in actions:
                if action['type'] == 'insert':
                    db.session.add(action['obj'])
                elif action['type'] == 'update':
                    action['obj'].status = action['new_value']
                    action['obj'].marked_by = teacher_id

            if actions:
                db.session.flush()

            for action in actions:
                if action['type'] == 'insert':
                    inserted_count += 1
                    log_action(
                        user_id=teacher_id,
                        action='CREATE_ATTENDANCE',
                        table_name='attendance',
                        record_id=action['obj'].attendance_id,
                        old_value=None,
                        new_value=action['new_value'],
                        detail=f"Bulk imported attendance for Student Roll {action['roll_number']} as {action['new_value']}"
                    )
                elif action['type'] == 'update':
                    updated_count += 1
                    log_action(
                        user_id=teacher_id,
                        action='UPDATE_ATTENDANCE',
                        table_name='attendance',
                        record_id=action['obj'].attendance_id,
                        old_value=action['old_value'],
                        new_value=action['new_value'],
                        detail=f"Bulk updated attendance for Student Roll {action['roll_number']} from {action['old_value']} to {action['new_value']}"
                    )

        return {
            'success': True,
            'inserted': inserted_count,
            'updated': updated_count,
            'errors': []
        }
    except Exception as e:
        db.session.rollback()
        return {
            'success': False,
            'inserted': 0,
            'updated': 0,
            'errors': [{'row': 0, 'reason': f"Database save error: {str(e)}"}]
        }

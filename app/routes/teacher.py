from datetime import datetime, timedelta, date
import math
from flask import Blueprint, request, jsonify, render_template, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models.user import User
from app.models.student import Student, StudentSubject
from app.models.subject import Subject, TeacherSubject, Timetable
from app.models.attendance import Attendance
from app.utils.decorators import role_required
from app.utils.audit import log_action
from app.services.attendance_service import (
    calculate_attendance_percentage,
    get_attendance_counts_by_student_for_subject,
    get_attendance_counts_for_subject,
    get_attendance_counts_for_subjects_between,
    process_bulk_attendance_csv,
)
from app.services.report_service import generate_excel_report, generate_pdf_report
from app.services.prediction_service import get_attendance_predictions

teacher_bp = Blueprint('teacher', __name__)

# --- Helper function for Timetable Checking ---
def check_timetable_slot(subject_id: int, slot_id: int = None) -> bool:
    """
    Validates if current system time falls within the subject's scheduled slot
    with a ±30 minute grace window.
    """
    from zoneinfo import ZoneInfo
    tz_name = current_app.config.get('TIMEZONE', 'Asia/Kolkata')
    now = datetime.now(ZoneInfo(tz_name))
    day_str = now.strftime('%a') # Mon, Tue, etc.
    
    if slot_id:
        # Verify slot belongs to the subject and is active
        slot = Timetable.query.filter_by(slot_id=slot_id, is_active=True).first()
        if not slot or slot.subject_id != subject_id:
            return False
        slots = [slot]
    else:
        slots = Timetable.query.filter_by(subject_id=subject_id, is_active=True).all()

    if not slots:
        # If no timetable is configured, allow marking by default
        return True

    for slot in slots:
        if slot.day_of_week == day_str:
            # Combine current date with slot start and end times and localize
            slot_start = datetime.combine(now.date(), slot.start_time).replace(tzinfo=ZoneInfo(tz_name))
            slot_end = datetime.combine(now.date(), slot.end_time).replace(tzinfo=ZoneInfo(tz_name))
            
            # Add grace windows
            grace_start = slot_start - timedelta(minutes=30)
            grace_end = slot_end + timedelta(minutes=30)
            
            if grace_start <= now <= grace_end:
                return True
                
    return False


# --- UI Page Templates ---
@teacher_bp.route('/teacher/dashboard', methods=['GET'])
@jwt_required()
@role_required('teacher')
def render_dashboard():
    return render_template('teacher/dashboard.html')

@teacher_bp.route('/teacher/reports', methods=['GET'])
@jwt_required()
@role_required('teacher')
def render_reports():
    return render_template('teacher/reports.html')

@teacher_bp.route('/teacher/attendance', defaults={'id': None}, methods=['GET'])
@teacher_bp.route('/teacher/attendance/<int:id>', methods=['GET'])
@jwt_required()
@role_required('teacher')
def render_mark_attendance(id):
    return render_template('teacher/mark.html', subject_id=id if id is not None else 'null')


# --- API v1 Routes ---

@teacher_bp.route('/api/v1/teacher/subjects', methods=['GET'])
@jwt_required()
@role_required('teacher')
def api_teacher_subjects():
    """
    GET /api/v1/teacher/subjects
    Returns subjects assigned to the logged-in teacher.
    """
    teacher_id = int(get_jwt_identity())
    assignments = TeacherSubject.query.filter_by(teacher_id=teacher_id, is_active=True).all()
    subject_list = []
    for ass in assignments:
        if ass.subject and ass.subject.is_active:
            subject_list.append(ass.subject.to_dict())
            
    return jsonify(subject_list)


@teacher_bp.route('/api/v1/teacher/students/<int:subject_id>', methods=['GET'])
@jwt_required()
@role_required('teacher')
def api_teacher_students(subject_id):
    """
    GET /api/v1/teacher/students/<subject_id>
    Returns all students registered for a subject through the student_subjects junction.
    """
    teacher_id = int(get_jwt_identity())
    
    # Verify teacher assignment to this subject
    assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
    if not assign:
         return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    # Query students through student_subjects junction table
    registrations = StudentSubject.query.filter_by(subject_id=subject_id, is_active=True).all()
    
    student_list = []
    for reg in registrations:
        if reg.student and reg.student.is_active:
            student_list.append(reg.student.to_dict())
            
    return jsonify(student_list)


@teacher_bp.route('/api/v1/teacher/attendance', methods=['GET'])
@jwt_required()
@role_required('teacher')
def api_get_attendance():
    """
    GET /api/v1/teacher/attendance
    Query params: subject_id, date
    Returns existing attendance records for that subject and date.
    """
    teacher_id = int(get_jwt_identity())
    subject_id = request.args.get('subject_id', type=int)
    date_str = request.args.get('date')
    
    if not subject_id or not date_str:
        return jsonify({'msg': 'Missing subject_id or date'}), 400
        
    try:
        date_val = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'msg': 'Invalid date format. Expected YYYY-MM-DD'}), 400
        
    # Verify teacher assignment to this subject
    assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
    if not assign:
        return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403
        
    records = Attendance.query.filter_by(subject_id=subject_id, date=date_val).all()
    
    return jsonify([
        {
            'student_id': r.student_id,
            'status': r.status,
            'attendance_id': r.attendance_id
        } for r in records
    ])


@teacher_bp.route('/api/v1/teacher/attendance', methods=['POST'])
@jwt_required()
@role_required('teacher')
def api_mark_attendance():
    """
    POST /api/v1/teacher/attendance
    Marks attendance for a class.
    Body keys: subject_id, date (YYYY-MM-DD), slot_id (optional), records: [{student_id, status}]
    """
    user_id = int(get_jwt_identity())
    claims = get_jwt()
    user_role = claims.get('role')
    
    data = request.get_json() or {}
    subject_id = data.get('subject_id')
    date_str = data.get('date')
    slot_id = data.get('slot_id')
    records = data.get('records', [])

    if not subject_id or not date_str or not records:
        return jsonify({'msg': 'Missing required fields'}), 400

    try:
        date_val = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'msg': 'Invalid date format. Expected YYYY-MM-DD'}), 400

    # Ensure teacher is assigned to this subject (Bypassable by Admin)
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=user_id, subject_id=subject_id, is_active=True).first()
        if not assign:
            return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    # Timetable validation (Bypassable by Admin)
    if user_role != 'admin':
        if not check_timetable_slot(subject_id, slot_id):
            return jsonify({'msg': 'Cannot mark attendance: Current time is outside the scheduled class slot'}), 400

    # Process records
    inserted = 0
    updated = 0

    for r in records:
        std_id = r.get('student_id')
        status = r.get('status', '').upper()

        if status not in ['PRESENT', 'ABSENT', 'LEAVE']:
            continue

        # Verify student registration for this subject (Bypassable by Admin if needed, but let's enforce it)
        registration = StudentSubject.query.filter_by(
            student_id=std_id,
            subject_id=subject_id,
            is_active=True
        ).first()
        if not registration or not registration.student or not registration.student.is_active:
            continue

        try:
            # Wrap in nested transaction / savepoint to handle database IntegrityError under concurrency
            with db.session.begin_nested():
                existing = Attendance.query.filter_by(
                    student_id=std_id,
                    subject_id=subject_id,
                    date=date_val
                ).first()

                if existing:
                    old_status = existing.status
                    if old_status != status:
                        existing.status = status
                        existing.marked_by = user_id
                        db.session.flush()
                        updated += 1
                        log_action(
                            user_id=user_id,
                            action='UPDATE_ATTENDANCE',
                            table_name='attendance',
                            record_id=existing.attendance_id,
                            old_value=old_status,
                            new_value=status,
                            detail=f"Updated attendance for student ID {std_id} in subject {subject_id} on {date_str} to {status}"
                        )
                else:
                    new_att = Attendance(
                        student_id=std_id,
                        subject_id=subject_id,
                        slot_id=slot_id,
                        date=date_val,
                        status=status,
                        marked_by=user_id
                    )
                    db.session.add(new_att)
                    db.session.flush()
                    inserted += 1
                    log_action(
                        user_id=user_id,
                        action='CREATE_ATTENDANCE',
                        table_name='attendance',
                        record_id=new_att.attendance_id,
                        old_value=None,
                        new_value=status,
                        detail=f"Marked attendance for student ID {std_id} in subject {subject_id} on {date_str} as {status}"
                    )
        except IntegrityError:
            # Under high concurrency, another thread may have inserted/updated the record.
            # Query the database using with_for_update() to bypass the repeatable read snapshot
            # and perform a fallback update if necessary.
            existing = Attendance.query.filter_by(
                student_id=std_id,
                subject_id=subject_id,
                date=date_val
            ).with_for_update().first()
            if existing:
                old_status = existing.status
                if old_status != status:
                    existing.status = status
                    existing.marked_by = user_id
                    updated += 1
                    log_action(
                        user_id=user_id,
                        action='UPDATE_ATTENDANCE',
                        table_name='attendance',
                        record_id=existing.attendance_id,
                        old_value=old_status,
                        new_value=status,
                        detail=f"Updated attendance for student ID {std_id} in subject {subject_id} on {date_str} to {status} (concurrency recovery)"
                    )

    from app.utils.db import transaction
    with transaction():
        pass
    return jsonify({'msg': 'Attendance marked successfully', 'inserted': inserted, 'updated': updated})


@teacher_bp.route('/api/v1/teacher/attendance/<int:id>', methods=['PUT'])
@jwt_required()
@role_required('teacher')
def api_edit_single_attendance(id):
    """
    PUT /api/v1/teacher/attendance/<id>
    Edits a single attendance record.
    """
    user_id = int(get_jwt_identity())
    claims = get_jwt()
    user_role = claims.get('role')

    att = Attendance.query.get_or_404(id)
    data = request.get_json() or {}
    status = data.get('status', '').upper()

    if status not in ['PRESENT', 'ABSENT', 'LEAVE']:
        return jsonify({'msg': 'Invalid status. Expected PRESENT, ABSENT, or LEAVE'}), 400

    # Ensure teacher is assigned (Bypassable by Admin)
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=user_id, subject_id=att.subject_id, is_active=True).first()
        if not assign:
            return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    old_status = att.status
    if old_status != status:
        att.status = status
        att.marked_by = user_id
    from app.utils.db import transaction
    with transaction():
        pass
        log_action(
            user_id=user_id,
            action='UPDATE_ATTENDANCE',
            table_name='attendance',
            record_id=att.attendance_id,
            old_value=old_status,
            new_value=status,
            detail=f"Edited attendance record ID {id} to {status}"
        )

    return jsonify({'msg': 'Attendance record updated successfully'})


@teacher_bp.route('/api/v1/teacher/attendance/bulk', methods=['POST'])
@jwt_required()
@role_required('teacher')
def api_bulk_upload_attendance():
    """
    POST /api/v1/teacher/attendance/bulk
    Uploads CSV and inserts/updates attendance inside an all-or-nothing transaction.
    """
    teacher_id = int(get_jwt_identity())
    subject_id = request.form.get('subject_id', type=int)

    if not subject_id:
        return jsonify({'msg': 'subject_id is required'}), 400

    # Verify teacher assignment
    assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
    if not assign:
         return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    if 'file' not in request.files:
        return jsonify({'msg': 'No file uploaded'}), 400

    file = request.files['file']
    if not file.filename.endswith('.csv'):
        return jsonify({'msg': 'Invalid file format. Only CSV files allowed'}), 400

    # Content length verification (Flask MAX_CONTENT_LENGTH handles up to 2MB, but do secondary safety checks)
    file_content = file.read()
    if len(file_content) > 2 * 1024 * 1024:
        return jsonify({'msg': 'File too large'}), 413

    csv_data = file_content.decode('utf-8')
    
    # Process the CSV
    result = process_bulk_attendance_csv(teacher_id, subject_id, csv_data)
    
    if not result.get('success', False):
        # Check if exceeds row limits inside csv
        errors = result.get('errors', [])
        if errors and any('500 rows limit' in err['reason'] for err in errors):
            return jsonify({'msg': 'File too large'}), 413
        return jsonify({'msg': 'Failed to process bulk upload', 'errors': errors}), 400

    return jsonify({
        'msg': 'Bulk upload completed successfully',
        'inserted': result['inserted'],
        'updated': result['updated']
    })


@teacher_bp.route('/api/v1/teacher/report/<int:subject_id>', methods=['GET'])
@jwt_required()
@role_required('teacher', 'admin')
def api_get_report(subject_id):
    """
    GET /api/v1/teacher/report/<subject_id>
    Calculates attendance percentage per student in a subject.
    """
    teacher_id = int(get_jwt_identity())
    user_role = get_jwt().get('role')
    
    # Verify assignment (Bypassable by Admin)
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
        if not assign:
             return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    start_date = None
    end_date = None
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass

    subject = Subject.query.get_or_404(subject_id)
    registrations = subject.registered_students
    students = [reg.student for reg in registrations if reg.is_active and reg.student.is_active]

    attendance_counts = get_attendance_counts_by_student_for_subject(subject_id, start_date=start_date, end_date=end_date)

    report = []
    for std in students:
        counts = attendance_counts.get(std.student_id, {'total': 0, 'present': 0, 'absent': 0, 'leave': 0})
        total = counts['total']
        present = counts['present']
        absent = counts['absent']
        leave = counts['leave']
        pct = calculate_attendance_percentage(present, total, leave)

        report.append({
            'student_id': std.student_id,
            'name': std.user.name if std.user else 'Unknown',
            'roll_number': std.roll_number,
            'present': present,
            'absent': absent,
            'leave': leave,
            'total': total,
            'percentage': pct
        })

    return jsonify(report)


@teacher_bp.route('/api/v1/teacher/report/<int:subject_id>/export', methods=['GET'])
@jwt_required()
@role_required('teacher', 'admin')
def api_export_excel(subject_id):
    """
    GET /api/v1/teacher/report/<subject_id>/export
    Streams the Excel sheet output file.
    """
    teacher_id = int(get_jwt_identity())
    user_role = get_jwt().get('role')
    
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
        if not assign:
             return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    excel_file = generate_excel_report(subject_id, teacher_id)
    
    return send_file(
        excel_file,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"Attendance_Subject_{subject_id}_{datetime.now().strftime('%Y%m%d')}.xlsx"
    )


@teacher_bp.route('/api/v1/teacher/report/<int:subject_id>/pdf', methods=['GET'])
@jwt_required()
@role_required('teacher', 'admin')
def api_export_pdf(subject_id):
    """
    GET /api/v1/teacher/report/<subject_id>/pdf
    Streams the PDF output file.
    """
    teacher_id = int(get_jwt_identity())
    user_role = get_jwt().get('role')
    
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
        if not assign:
             return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    pdf_file = generate_pdf_report(subject_id, teacher_id)
    
    return send_file(
        pdf_file,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"Attendance_Subject_{subject_id}_{datetime.now().strftime('%Y%m%d')}.pdf"
    )


@teacher_bp.route('/api/v1/teacher/prediction/<int:subject_id>', methods=['GET'])
@jwt_required()
@role_required('teacher', 'admin')
def api_predictions(subject_id):
    """
    GET /api/v1/teacher/prediction/<subject_id>
    Returns predictions for at-risk students.
    """
    teacher_id = int(get_jwt_identity())
    user_role = get_jwt().get('role')
    
    if user_role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=teacher_id, subject_id=subject_id, is_active=True).first()
        if not assign:
             return jsonify({'msg': 'Access denied: You are not assigned to this subject'}), 403

    preds = get_attendance_predictions(subject_id)
    return jsonify(preds)


@teacher_bp.route('/api/v1/teacher/dashboard', methods=['GET'])
@jwt_required()
@role_required('teacher', 'admin')
def api_teacher_dashboard_data():
    """
    GET /api/v1/teacher/dashboard
    Returns charts data for Chart.js
    """
    teacher_id = int(get_jwt_identity())
    user_role = get_jwt().get('role')
    
    if user_role == 'admin':
        # Admin can view dashboard data across all active subjects
        subjects = Subject.query.filter_by(is_active=True).all()
        subject_ids = [s.subject_id for s in subjects]
    else:
        # Query all active subjects assigned to this teacher
        assignments = TeacherSubject.query.filter_by(teacher_id=teacher_id, is_active=True).all()
        subject_ids = [a.subject_id for a in assignments if a.subject and a.subject.is_active]

    subject_wise_avg = []
    total_records = 0
    total_present = 0
    total_absent = 0
    total_leave = 0
    at_risk_count = 0

    for sid in subject_ids:
        subject = Subject.query.get(sid)
        preds = get_attendance_predictions(sid)
        
        # Calculate subject-wise average
        valid_students = [p for p in preds]
        if valid_students:
            avg_pct = sum(p['current_pct'] for p in valid_students) / len(valid_students)
        else:
            avg_pct = 100.0

        subject_wise_avg.append({
            'subject_code': subject.subject_code,
            'subject_name': subject.subject_name,
            'avg_pct': round(avg_pct, 2)
        })

        # At-risk count
        at_risk_count += sum(1 for p in preds if p['at_risk'])

        counts = get_attendance_counts_for_subject(sid)
        total_records += counts['total']
        total_present += counts['present']
        total_absent += counts['absent']
        total_leave += counts['leave']

    # Breakdown status rates
    if total_records > 0:
        present_pct = round((total_present / total_records) * 100, 2)
        absent_pct = round((total_absent / total_records) * 100, 2)
        leave_pct = round((total_leave / total_records) * 100, 2)
    else:
        present_pct = 100.0
        absent_pct = 0.0
        leave_pct = 0.0

    # Monthly Trends (last 6 months)
    # Generate past 6 months list
    now = datetime.now()
    months = []
    for i in range(5, -1, -1):
        target_date = now - timedelta(days=i*30)
        months.append(target_date.strftime('%Y-%m'))

    monthly_trend = []
    for month in months:
        # Query attendance for teacher's subjects in this month
        month_start = datetime.strptime(month + "-01", '%Y-%m-%d').date()
        if month_start.month == 12:
            month_end = date(month_start.year + 1, 1, 1)
        else:
            month_end = date(month_start.year, month_start.month + 1, 1)

        counts = get_attendance_counts_for_subjects_between(subject_ids, month_start, month_end)
        m_pct = calculate_attendance_percentage(counts['present'], counts['total'], counts['leave'])

        monthly_trend.append({
            'month': month_start.strftime('%B'),
            'avg_pct': m_pct
        })

    return jsonify({
        'subject_wise_avg': subject_wise_avg,
        'monthly_trend': monthly_trend,
        'status_breakdown': {
            'present_pct': present_pct,
            'absent_pct': absent_pct,
            'leave_pct': leave_pct
        },
        'at_risk_count': at_risk_count
    })

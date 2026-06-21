import math
from flask import Blueprint, request, jsonify, render_template, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.student import Student
from app.utils.decorators import role_required
from app.services.attendance_service import calculate_attendance_percentage, get_attendance_counts_by_subject_for_student
from app.services.report_service import log_action

student_bp = Blueprint('student', __name__)

# --- Page Rendering ---
@student_bp.route('/student/dashboard', methods=['GET'])
@jwt_required()
@role_required('student')
def render_dashboard():
    return render_template('student/dashboard.html')


# --- API v1 Routes ---

@student_bp.route('/api/v1/student/dashboard', methods=['GET'])
@jwt_required()
@role_required('student')
def api_student_dashboard():
    """
    GET /api/v1/student/dashboard
    Returns student's subject-wise attendance percentages, totals, and risk status.
    """
    user_id = int(get_jwt_identity())
    student = Student.query.filter_by(user_id=user_id, is_active=True).first_or_404()

    registrations = student.registered_subjects
    dashboard_data = []

    attendance_counts = get_attendance_counts_by_subject_for_student(student.student_id)

    for reg in registrations:
        if not reg.is_active or not reg.subject or not reg.subject.is_active:
            continue

        subject = reg.subject
        # Timetable slots per week
        slots_per_week = len(subject.timetable_slots)
        if slots_per_week == 0:
            slots_per_week = 2  # default fallback
        total_classes = subject.total_weeks * slots_per_week

        counts = attendance_counts.get(subject.subject_id, {'total': 0, 'present': 0, 'absent': 0, 'leave': 0})
        classes_held = counts['total']
        present = counts['present']
        absent = counts['absent']
        leave = counts['leave']

        pct = calculate_attendance_percentage(present, classes_held, leave)

        from app.services.prediction_service import calculate_recovery_classes
        # Predictions
        classes_remaining = max(0, total_classes - classes_held)
        needed = calculate_recovery_classes(classes_held, present)
        
        # Check if they can recover by the end of the term
        denominator_end = total_classes - leave
        if denominator_end > 0:
            max_possible_pct = ((present + classes_remaining) / denominator_end) * 100.0
        else:
            max_possible_pct = 100.0
        cannot_recover = max_possible_pct < 75.0
        at_risk = (pct < 75.0) or cannot_recover

        dashboard_data.append({
            'subject_id': subject.subject_id,
            'subject_code': subject.subject_code,
            'subject_name': subject.subject_name,
            'percentage': pct,
            'present': present,
            'absent': absent,
            'leave': leave,
            'total': classes_held,
            'needed': needed,
            'at_risk': at_risk,
            'cannot_recover': cannot_recover
        })

    return jsonify({
        'student_name': student.user.name if student.user else 'Unknown',
        'roll_number': student.roll_number,
        'semester': student.semester,
        'department': student.user.department.name if student.user and student.user.department else 'N/A',
        'subjects': dashboard_data
    })


@student_bp.route('/api/v1/student/attendance/export', methods=['GET'])
@jwt_required()
@role_required('student')
def api_student_export_excel():
    """
    GET /api/v1/student/attendance/export
    Downloads personal attendance summary report.
    """
    user_id = int(get_jwt_identity())
    student = Student.query.filter_by(user_id=user_id, is_active=True).first_or_404()

    # We import here to avoid circular imports
    from app.services.report_service import generate_student_excel_report
    
    excel_file = generate_student_excel_report(student.student_id, user_id)
    
    return send_file(
        excel_file,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"Attendance_Summary_{student.roll_number}.xlsx"
    )

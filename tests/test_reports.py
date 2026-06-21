import json
from datetime import date
from app.extensions import db
from app.models.attendance import Attendance
from app.models.audit_log import AuditLog
from app.services.attendance_service import calculate_attendance_percentage
from app.services.prediction_service import get_attendance_predictions
from app.services.report_service import generate_excel_report, generate_pdf_report

def test_percentage_calculation():
    # Present = 8, Total = 10, Leave = 0 -> 80%
    assert calculate_attendance_percentage(8, 10, 0) == 80.0
    
    # Present = 0, Total = 0 -> 100.0%
    assert calculate_attendance_percentage(0, 0, 0) == 100.0


def test_leave_excluded_from_total():
    # Present = 7, Total = 10, Leave = 2.
    # Formula: PRESENT / (TOTAL - LEAVE) * 100 = 7 / (10 - 2) * 100 = 7/8 * 100 = 87.5%
    assert calculate_attendance_percentage(7, 10, 2) == 87.5

    # If TOTAL - LEAVE = 0, defaults to 100%
    assert calculate_attendance_percentage(0, 2, 2) == 100.0


def test_prediction_at_risk_flag(app):
    # Subject total weeks = 16. Timetable has 1 slot/week. Total class = 16.
    # Case 1: Student has 4 classes held, present 1.
    # Classes remaining = 12.
    # Needed for 75% = ceil(0.75 * 16) - 1 = 12 - 1 = 11.
    # Needed (11) <= Remaining (12) -> Student CAN recover.
    # But current % = 1 / 4 = 25% (<75%), so still flagged as 'at_risk' = True, but 'cannot_recover' = False.
    with app.app_context():
        # Clear any existing attendance
        Attendance.query.delete()
        
        # Add 4 records (1 PRESENT, 3 ABSENT)
        for i in range(1, 5):
            att = Attendance(
                student_id=1,
                subject_id=1,
                date=date(2026, 6, i),
                status="PRESENT" if i == 1 else "ABSENT",
                marked_by=2
            )
            db.session.add(att)
        db.session.commit()

        preds = get_attendance_predictions(1)
        student_pred = next(p for p in preds if p['student_id'] == 1)
        assert student_pred['current_pct'] == 25.0
        assert student_pred['needed'] == 11
        assert student_pred['classes_remaining'] == 12
        assert student_pred['at_risk'] is True
        assert student_pred['cannot_recover'] is False

        # Case 2: Add 2 more ABSENT classes. Total classes held = 6, present = 1.
        # Classes remaining = 10.
        # Needed = 12 - 1 = 11.
        # Needed (11) > Remaining (10) -> Student CANNOT recover!
        for i in range(5, 7):
            att = Attendance(
                student_id=1,
                subject_id=1,
                date=date(2026, 6, i),
                status="ABSENT",
                marked_by=2
            )
            db.session.add(att)
        db.session.commit()

        preds = get_attendance_predictions(1)
        student_pred = next(p for p in preds if p['student_id'] == 1)
        assert student_pred['needed'] == 11
        assert student_pred['classes_remaining'] == 10
        assert student_pred['at_risk'] is True
        assert student_pred['cannot_recover'] is True


def test_excel_export_creates_file(app):
    with app.app_context():
        excel_data = generate_excel_report(1, 2)
        assert excel_data is not None
        # Check that it's a valid BytesIO object with bytes content
        assert len(excel_data.getvalue()) > 0


def test_pdf_export_creates_file(app):
    with app.app_context():
        pdf_data = generate_pdf_report(1, 2)
        assert pdf_data is not None
        assert len(pdf_data.getvalue()) > 0


def test_export_is_logged_in_audit(app):
    with app.app_context():
        # Clear audit logs first
        AuditLog.query.delete()
        db.session.commit()

        # Run excel generation
        generate_excel_report(1, 2)
        
        # Verify log entry
        log_excel = AuditLog.query.filter_by(action='EXPORT_EXCEL').first()
        assert log_excel is not None
        assert log_excel.table_name == 'attendance'
        assert "Subject 1, exported by user 2" in log_excel.detail

        # Run pdf generation
        generate_pdf_report(1, 2)
        
        # Verify log entry
        log_pdf = AuditLog.query.filter_by(action='EXPORT_PDF').first()
        assert log_pdf is not None
        assert log_pdf.table_name == 'attendance'
        assert "Subject 1, exported by user 2" in log_pdf.detail

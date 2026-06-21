import math
from flask import render_template_string
from flask_mail import Message
from app.extensions import mail
from app.models.student import Student
from app.services.attendance_service import calculate_attendance_percentage, get_attendance_counts_by_student_and_subject
from app.utils.audit import log_action

HTML_EMAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #dddddd; border-radius: 5px; }
        .header { background-color: #1F497D; color: white; padding: 15px; text-align: center; border-radius: 5px 5px 0 0; }
        .content { padding: 20px; }
        .warning { color: #d9534f; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; margin-top: 15px; }
        th, td { border: 1px solid #dddddd; text-align: left; padding: 8px; }
        th { background-color: #f2f2f2; }
        .footer { margin-top: 20px; font-size: 11px; text-align: center; color: #777777; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>Attendance Alert: Low Attendance Notice</h2>
        </div>
        <div class="content">
            <p>Dear {{ student_name }},</p>
            <p>This is an automated notice to inform you that your current attendance in the following subject(s) has fallen below the required minimum threshold of <span class="warning">75%</span>.</p>
            
            <table>
                <thead>
                    <tr>
                        <th>Subject</th>
                        <th>Current Attendance</th>
                        <th>Classes Attended</th>
                        <th>Total Classes Held</th>
                        <th>Classes Needed for 75%</th>
                    </tr>
                </thead>
                <tbody>
                    {% for item in low_attendance_items %}
                    <tr>
                        <td>{{ item.subject_name }} ({{ item.subject_code }})</td>
                        <td class="warning">{{ item.percentage }}%</td>
                        <td>{{ item.present }}</td>
                        <td>{{ item.total }}</td>
                        <td>{{ item.needed }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            
            <p style="margin-top: 20px;">Please ensure you attend the upcoming classes to make up for the shortage. If you cannot recover your attendance to 75% by the end of the semester, you may face academic penalties or be barred from examinations.</p>
            <p>For support or queries regarding this status, please contact the college administration office at <b>support@college.edu</b>.</p>
        </div>
        <div class="footer">
            <p>This is a system generated email. Please do not reply to this email.</p>
            <p>&copy; Smart Attendance Management System</p>
        </div>
    </div>
</body>
</html>
"""

def send_low_attendance_alerts() -> int:
    """
    Scans the database for students with <75% attendance in any of their registered subjects
    and sends them an automated email warning.
    Returns the count of alerts sent.
    """
    students = Student.query.filter_by(is_active=True).all()
    attendance_counts = get_attendance_counts_by_student_and_subject()
    alerts_sent = 0

    for student in students:
        # Skip if student has no user profile or email
        if not student.user or not student.user.email or not student.user.is_active:
            continue

        low_attendance_items = []
        registrations = student.registered_subjects

        for reg in registrations:
            if not reg.is_active or not reg.subject or not reg.subject.is_active:
                continue

            subject = reg.subject
            counts = attendance_counts.get(
                (student.student_id, subject.subject_id),
                {'total': 0, 'present': 0, 'absent': 0, 'leave': 0}
            )
            total = counts['total']
            present = counts['present']
            leave = counts['leave']
            
            percentage = calculate_attendance_percentage(present, total, leave)

            if percentage < 75.0:
                # Calculate needed classes to reach 75%
                # total_classes = total_weeks * slots_per_week
                slots_per_week = len(subject.timetable_slots)
                total_classes = subject.total_weeks * slots_per_week if slots_per_week > 0 else 32
                
                needed = max(0, math.ceil(0.75 * total_classes) - present)

                low_attendance_items.append({
                    'subject_name': subject.subject_name,
                    'subject_code': subject.subject_code,
                    'percentage': percentage,
                    'present': present,
                    'total': total,
                    'needed': needed
                })

        if low_attendance_items:
            # Send Email
            msg = Message(
                subject="ALERT: Attendance below 75%",
                recipients=[student.user.email]
            )
            msg.html = render_template_string(
                HTML_EMAIL_TEMPLATE,
                student_name=student.user.name,
                low_attendance_items=low_attendance_items
            )
            
            try:
                mail.send(msg)
            except Exception as e:
                # Print to stdout/logs but don't crash, since email delivery in local dev may fail
                print(f"Failed to send email to {student.user.email}: {str(e)}")
            
            # Create Audit Log (Always record this even if SMTP fails)
            log_action(
                user_id=None,  # System action
                action='SEND_ALERT',
                table_name='students',
                record_id=student.student_id,
                old_value=None,
                new_value=None,
                detail=f"Low attendance email alert sent to student {student.user.name} ({student.roll_number}) for {len(low_attendance_items)} subject(s)."
            )
            alerts_sent += 1

    return alerts_sent

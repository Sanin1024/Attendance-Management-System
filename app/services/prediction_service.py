import math
from app.models.student import Student
from app.models.subject import Subject
from app.services.attendance_service import calculate_attendance_percentage, get_attendance_counts_by_student_for_subject

def get_attendance_predictions(subject_id: int) -> list:
    """
    Computes mathematical attendance predictions for all students registered in a subject.
    
    Formula:
        slots_per_week = count of slots in timetable for this subject
        total_classes = total_weeks * slots_per_week
        classes_held = total attendance records registered for this subject so far
        classes_remaining = total_classes - classes_held
        current_present = present count so far
        needed = max(0, ceil(0.75 * total_classes) - current_present)
        cannot_recover = True if needed > classes_remaining
        at_risk = True if current_attendance < 75% OR cannot_recover
    """
    subject = Subject.query.get_or_404(subject_id)
    
    # Slots per week
    slots_per_week = len(subject.timetable_slots)
    # Fallback to a default if no slots configured
    if slots_per_week == 0:
        slots_per_week = 2 # assume 2 slots/week default

    total_classes = subject.total_weeks * slots_per_week
    
    # Registered students
    registrations = subject.registered_students
    students = [reg.student for reg in registrations if reg.is_active and reg.student.is_active]

    attendance_counts = get_attendance_counts_by_student_for_subject(subject_id)

    predictions = []

    for std in students:
        counts = attendance_counts.get(std.student_id, {'total': 0, 'present': 0, 'absent': 0, 'leave': 0})
        classes_held = counts['total']
        current_present = counts['present']
        current_leave = counts['leave']
        
        current_pct = calculate_attendance_percentage(current_present, classes_held, current_leave)
        
        classes_remaining = max(0, total_classes - classes_held)
        
        needed = max(0, math.ceil(0.75 * total_classes) - current_present)
        cannot_recover = needed > classes_remaining
        
        at_risk = (current_pct < 75.0) or cannot_recover

        predictions.append({
            'student_id': std.student_id,
            'name': std.user.name if std.user else 'Unknown',
            'roll_number': std.roll_number,
            'current_pct': current_pct,
            'classes_held': classes_held,
            'classes_remaining': classes_remaining,
            'needed': needed,
            'at_risk': at_risk,
            'cannot_recover': cannot_recover
        })

    return predictions


def calculate_recovery_classes(total: int, present: int) -> int:
    """
    Formula: required = ceil((0.75 * total - present) / (1 - 0.75))
    If already >= 75%, returns 0.
    """
    current_pct = (present / total * 100.0) if total > 0 else 0.0
    if current_pct >= 75.0:
        return 0
    val = (0.75 * total - present) / 0.25
    return max(0, math.ceil(val))


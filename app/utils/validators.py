import re
from email_validator import validate_email, EmailNotValidError

def is_valid_email(email: str) -> bool:
    try:
        validate_email(email, check_deliverability=False)
        return True
    except EmailNotValidError:
        return False

def is_strong_password(password: str) -> bool:
    # Minimum 8 characters, at least 1 letter and 1 number
    if len(password) < 8:
        return False
    if not any(char.isdigit() for char in password):
        return False
    if not any(char.isalpha() for char in password):
        return False
    return True

def validate_csv_row(row_idx: int, row: dict) -> str:
    """
    Validates a CSV row for bulk attendance upload.
    Returns None if valid, or a string describing the error.
    Expected columns: roll_number, date (YYYY-MM-DD), status (PRESENT/ABSENT/LEAVE)
    """
    roll = row.get('roll_number')
    date_str = row.get('date')
    status = row.get('status')

    if not roll:
        return "Missing roll_number"
    if not date_str:
        return "Missing date"
    if not status:
        return "Missing status"

    # Validate status
    if status.upper() not in ['PRESENT', 'ABSENT', 'LEAVE']:
        return f"Invalid status: '{status}'. Must be PRESENT, ABSENT, or LEAVE."

    # Validate date format YYYY-MM-DD
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return f"Invalid date format: '{date_str}'. Must be YYYY-MM-DD."

    return None

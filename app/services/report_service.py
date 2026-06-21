import os
from datetime import datetime
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas
from app.models.subject import Subject
from app.models.student import Student
from app.services.attendance_service import (
    calculate_attendance_percentage,
    get_attendance_counts_by_student_for_subject,
    get_attendance_counts_by_subject_for_student,
)
from app.utils.audit import log_action

def sanitize_for_excel(val):
    """
    Prevents Excel Formula Injection (CSV Injection) by prepending a single quote
    if a string value starts with formula characters (=, +, -, @).
    """
    if isinstance(val, str) and val and val[0] in ['=', '+', '-', '@']:
        return "'" + val
    return val

# Custom Canvas for Page Numbering in PDF
class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#666666"))
        
        # Draw header
        self.drawString(54, 750, "Smart Attendance Manager - Official Report")
        self.setStrokeColor(colors.HexColor("#CCCCCC"))
        self.setLineWidth(0.5)
        self.line(54, 742, self._pagesize[0] - 54, 742)
        
        # Draw footer
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(self._pagesize[0] - 54, 36, page_text)
        self.drawString(54, 36, f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.restoreState()


def get_subject_attendance_data(subject_id: int):
    """
    Helper to fetch and calculate attendance records for Excel/PDF exports.
    """
    subject = Subject.query.get_or_404(subject_id)
    
    # Query all students registered for this subject
    registrations = subject.registered_students
    students = [reg.student for reg in registrations if reg.is_active and reg.student.is_active]

    records = []
    
    attendance_counts = get_attendance_counts_by_student_for_subject(subject_id)

    # For each student, compute counts
    for std in students:
        counts = attendance_counts.get(std.student_id, {'total': 0, 'present': 0, 'absent': 0, 'leave': 0})
        total = counts['total']
        present = counts['present']
        absent = counts['absent']
        leave = counts['leave']
        
        pct = calculate_attendance_percentage(present, total, leave)
        
        records.append({
            'roll_number': sanitize_for_excel(std.roll_number),
            'name': sanitize_for_excel(std.user.name if std.user else 'Unknown'),
            'present': present,
            'absent': absent,
            'leave': leave,
            'total': total,
            'percentage': pct
        })
        
    return subject, records


def generate_excel_report(subject_id: int, user_id: int) -> BytesIO:
    """
    Generates an Excel attendance report for a subject.
    """
    from app.models.user import User
    from app.models.subject import TeacherSubject
    user = User.query.get(user_id)
    if not user:
        raise PermissionError("User not found")
    if user.role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=user_id, subject_id=subject_id, is_active=True).first()
        if not assign:
            raise PermissionError("Access denied: You are not assigned to this subject")

    subject, records = get_subject_attendance_data(subject_id)
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance Summary"
    
    # Style definitions
    font_title = Font(name="Calibri", size=16, bold=True, color="1F497D")
    font_subtitle = Font(name="Calibri", size=11, italic=True)
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_data = Font(name="Calibri", size=11)
    
    fill_header = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    fill_red = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    fill_yellow = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    fill_green = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    
    font_red = Font(name="Calibri", size=11, color="9C0006")
    font_yellow = Font(name="Calibri", size=11, color="9C6500")
    font_green = Font(name="Calibri", size=11, color="006100")
    
    border_thin = Border(
        left=Side(style='thin', color='CCCCCC'),
        right=Side(style='thin', color='CCCCCC'),
        top=Side(style='thin', color='CCCCCC'),
        bottom=Side(style='thin', color='CCCCCC')
    )
    
    # 1. Title Row
    ws['A1'] = "Smart Attendance Management System"
    ws['A1'].font = font_title
    ws.merge_cells("A1:G1")
    
    # 2. Metadata Rows
    ws['A2'] = f"Subject: {subject.subject_name} ({subject.subject_code})"
    ws['A2'].font = Font(name="Calibri", size=11, bold=True)
    
    ws['A3'] = f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ws['A3'].font = font_subtitle
    
    ws.append([]) # Blank row
    
    # 3. Headers
    headers = ["Roll No", "Student Name", "Present Days", "Absent Days", "Leave Days", "Total Classes", "Attendance %"]
    ws.append(headers)
    
    header_row_idx = 5
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=header_row_idx, column=col_idx)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border_thin
    
    # 4. Data
    for rec in records:
        row = [
            rec['roll_number'],
            rec['name'],
            rec['present'],
            rec['absent'],
            rec['leave'],
            rec['total'],
            rec['percentage'] / 100.0  # write as decimal for Excel % formatting
        ]
        ws.append(row)
        curr_row = ws.max_row
        
        # Apply data formatting
        for col_idx in range(1, 8):
            cell = ws.cell(row=curr_row, column=col_idx)
            cell.font = font_data
            cell.border = border_thin
            if col_idx in [3, 4, 5, 6, 7]:
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(horizontal="left")
                
        # Format percentage cell
        pct_cell = ws.cell(row=curr_row, column=7)
        pct_cell.number_format = '0.0%'
        
        # Apply conditional formatting
        pct_value = rec['percentage']
        if pct_value < 75.0:
            pct_cell.fill = fill_red
            pct_cell.font = font_red
        elif pct_value <= 85.0:
            pct_cell.fill = fill_yellow
            pct_cell.font = font_yellow
        else:
            pct_cell.fill = fill_green
            pct_cell.font = font_green
            
    # Freeze header row
    ws.freeze_panes = 'A6'
    
    # Auto-fit columns
    from openpyxl.utils import get_column_letter
    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for row_idx in range(5, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    out = BytesIO()
    wb.save(out)
    out.seek(0)
    
    # Log Action in Audit Trail
    log_action(
        user_id=user_id,
        action='EXPORT_EXCEL',
        table_name='attendance',
        record_id=None,
        old_value=None,
        new_value=None,
        detail=f"Subject {subject_id}, exported by user {user_id}"
    )
    
    return out


def generate_pdf_report(subject_id: int, user_id: int) -> BytesIO:
    """
    Generates a PDF attendance report for a subject.
    """
    from app.models.user import User
    from app.models.subject import TeacherSubject
    user = User.query.get(user_id)
    if not user:
        raise PermissionError("User not found")
    if user.role != 'admin':
        assign = TeacherSubject.query.filter_by(teacher_id=user_id, subject_id=subject_id, is_active=True).first()
        if not assign:
            raise PermissionError("Access denied: You are not assigned to this subject")

    subject, records = get_subject_attendance_data(subject_id)
    
    buffer = BytesIO()
    
    # Setup document
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=72,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    # Custom Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=18,
        textColor=colors.HexColor('#1F497D'),
        spaceAfter=15
    )
    
    meta_style = ParagraphStyle(
        'MetaStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        spaceAfter=5
    )
    
    table_text_style = ParagraphStyle(
        'TableText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9
    )
    
    table_hdr_style = ParagraphStyle(
        'TableHdrText',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        textColor=colors.white
    )

    story = []
    
    # Header Section
    story.append(Paragraph("Smart Attendance Management System", title_style))
    story.append(Paragraph(f"<b>Subject Name:</b> {subject.subject_name} ({subject.subject_code})", meta_style))
    
    # Get teacher name
    teacher_names = [ts.teacher.name for ts in subject.assigned_teachers if ts.is_active]
    teacher_str = ", ".join(teacher_names) if teacher_names else "N/A"
    story.append(Paragraph(f"<b>Instructor:</b> {teacher_str}", meta_style))
    story.append(Paragraph(f"<b>Semester:</b> {subject.semester} | <b>Total Weeks:</b> {subject.total_weeks}", meta_style))
    story.append(Paragraph(f"<b>Generated on:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", meta_style))
    story.append(Spacer(1, 20))
    
    # Table headers
    headers = [
        Paragraph("<b>Roll No</b>", table_hdr_style),
        Paragraph("<b>Student Name</b>", table_hdr_style),
        Paragraph("<b>Present</b>", table_hdr_style),
        Paragraph("<b>Absent</b>", table_hdr_style),
        Paragraph("<b>Leave</b>", table_hdr_style),
        Paragraph("<b>Total</b>", table_hdr_style),
        Paragraph("<b>Percentage</b>", table_hdr_style)
    ]
    
    table_data = [headers]
    
    # Define row styles
    row_styles = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F497D')),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('TOPPADDING', (0, 0), (-1, 0), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
    ]
    
    row_idx = 1
    for rec in records:
        # Wrap in paragraphs for reportlab table
        pct = rec['percentage']
        pct_text = f"{pct}%"
        
        # Color coding row cells or specifically percentage
        row = [
            Paragraph(rec['roll_number'], table_text_style),
            Paragraph(rec['name'], table_text_style),
            Paragraph(str(rec['present']), table_text_style),
            Paragraph(str(rec['absent']), table_text_style),
            Paragraph(str(rec['leave']), table_text_style),
            Paragraph(str(rec['total']), table_text_style),
            Paragraph(pct_text, table_text_style)
        ]
        table_data.append(row)
        
        # Apply conditional coloring for the percentage column (column index 6) or whole row
        if pct < 75.0:
            row_styles.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#FFD0D0')))
            row_styles.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#9C0006')))
        elif pct <= 85.0:
            row_styles.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#FFF3CD')))
            row_styles.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#856404')))
        else:
            row_styles.append(('BACKGROUND', (6, row_idx), (6, row_idx), colors.HexColor('#D4EDDA')))
            row_styles.append(('TEXTCOLOR', (6, row_idx), (6, row_idx), colors.HexColor('#155724')))
            
        row_styles.append(('TOPPADDING', (0, row_idx), (-1, row_idx), 6))
        row_styles.append(('BOTTOMPADDING', (0, row_idx), (-1, row_idx), 6))
        row_idx += 1
        
    t = Table(table_data, colWidths=[90, 150, 50, 50, 50, 50, 64])
    t.setStyle(TableStyle(row_styles))
    
    story.append(t)
    
    # Build Document
    doc.build(story, canvasmaker=NumberedCanvas)
    
    buffer.seek(0)
    
    # Log Action in Audit Trail
    log_action(
        user_id=user_id,
        action='EXPORT_PDF',
        table_name='attendance',
        record_id=None,
        old_value=None,
        new_value=None,
        detail=f"Subject {subject_id}, exported by user {user_id}"
    )
    
    return buffer


def generate_student_excel_report(student_id: int, user_id: int) -> BytesIO:
    """
    Generates a personalized Excel report for a student across all registered subjects.
    """
    student = Student.query.get_or_404(student_id)
    registrations = student.registered_subjects
    
    wb = Workbook()
    ws = wb.active
    ws.title = "My Attendance Summary"
    
    font_title = Font(name="Calibri", size=16, bold=True, color="1F497D")
    font_subtitle = Font(name="Calibri", size=11, italic=True)
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_data = Font(name="Calibri", size=11)
    
    fill_header = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    fill_red = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    fill_yellow = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    fill_green = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
    
    font_red = Font(name="Calibri", size=11, color="9C0006")
    font_yellow = Font(name="Calibri", size=11, color="9C6500")
    font_green = Font(name="Calibri", size=11, color="006100")
    
    border_thin = Border(
        left=Side(style='thin', color='CCCCCC'),
        right=Side(style='thin', color='CCCCCC'),
        top=Side(style='thin', color='CCCCCC'),
        bottom=Side(style='thin', color='CCCCCC')
    )
    
    # 1. Title Row
    ws['A1'] = "Student Attendance Report"
    ws['A1'].font = font_title
    ws.merge_cells("A1:G1")
    
    # 2. Metadata Rows
    ws['A2'] = f"Student Name: {sanitize_for_excel(student.user.name)} | Roll No: {sanitize_for_excel(student.roll_number)}"
    ws['A2'].font = Font(name="Calibri", size=11, bold=True)
    ws['A3'] = f"Semester: {student.semester} | Department: {sanitize_for_excel(student.user.department.name) if student.user and student.user.department else 'N/A'}"
    ws['A3'].font = Font(name="Calibri", size=11, italic=True)
    ws['A4'] = f"Exported on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ws['A4'].font = font_subtitle
    
    ws.append([]) # Blank
    
    # 3. Headers
    headers = ["Subject Code", "Subject Name", "Present Days", "Absent Days", "Leave Days", "Total Classes", "Attendance %"]
    ws.append(headers)
    
    header_row_idx = 6
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=header_row_idx, column=col_idx)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border_thin
        
    attendance_counts = get_attendance_counts_by_subject_for_student(student_id)

    # 4. Data
    for reg in registrations:
        if not reg.is_active or not reg.subject or not reg.subject.is_active:
            continue
        sub = reg.subject
        counts = attendance_counts.get(sub.subject_id, {'total': 0, 'present': 0, 'absent': 0, 'leave': 0})
        total = counts['total']
        present = counts['present']
        absent = counts['absent']
        leave = counts['leave']
        pct = calculate_attendance_percentage(present, total, leave)
        
        ws.append([
            sanitize_for_excel(sub.subject_code),
            sanitize_for_excel(sub.subject_name),
            present,
            absent,
            leave,
            total,
            pct / 100.0  # written as decimal for percentage styling
        ])
        
        curr_row = ws.max_row
        for col_idx in range(1, 8):
            cell = ws.cell(row=curr_row, column=col_idx)
            cell.font = font_data
            cell.border = border_thin
            if col_idx in [3, 4, 5, 6, 7]:
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(horizontal="left")
                
        pct_cell = ws.cell(row=curr_row, column=7)
        pct_cell.number_format = '0.0%'
        
        # Style percentages
        if pct < 75.0:
            pct_cell.fill = fill_red
            pct_cell.font = font_red
        elif pct <= 85.0:
            pct_cell.fill = fill_yellow
            pct_cell.font = font_yellow
        else:
            pct_cell.fill = fill_green
            pct_cell.font = font_green
            
    ws.freeze_panes = 'A7'
    
    # Auto column width sizing
    from openpyxl.utils import get_column_letter
    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for row_idx in range(6, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)
        
    out = BytesIO()
    wb.save(out)
    out.seek(0)
    
    # Log Action in Audit Trail
    log_action(
        user_id=user_id,
        action='EXPORT_EXCEL',
        table_name='attendance',
        record_id=None,
        old_value=None,
        new_value=None,
        detail=f"Personal attendance summary exported by student user {user_id}"
    )
    
    return out

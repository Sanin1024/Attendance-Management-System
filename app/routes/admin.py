from datetime import datetime, timedelta, date
from flask import Blueprint, request, jsonify, render_template
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.student import Department, Student, StudentSubject
from app.models.subject import Subject, TeacherSubject, Timetable
from app.models.audit_log import AuditLog
from app.utils.decorators import role_required
from app.utils.audit import log_action
from app.utils.validators import is_valid_email, is_strong_password
from app.models.attendance import Attendance
from app.services.attendance_service import (
    calculate_attendance_percentage,
    get_attendance_counts_by_student,
    get_overall_attendance_counts,
    get_attendance_counts_for_subjects_between,
    get_attendance_counts_for_subjects,
    get_attendance_counts_by_student_for_subject,
)

admin_bp = Blueprint('admin', __name__)

# --- Page Rendering Routes ---
@admin_bp.route('/admin/dashboard', methods=['GET'])
@jwt_required()
@role_required('admin')
def render_dashboard():
    return render_template('admin/dashboard.html')

@admin_bp.route('/admin/users', methods=['GET'])
@jwt_required()
@role_required('admin')
def render_users_mgmt():
    return render_template('admin/users.html')

@admin_bp.route('/admin/subjects', methods=['GET'])
@jwt_required()
@role_required('admin')
def render_subjects_mgmt():
    return render_template('admin/subjects.html')


# --- API v1 Routes ---

@admin_bp.route('/api/v1/admin/dashboard-stats', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_dashboard_stats():
    """
    GET /api/v1/admin/dashboard-stats
    Returns overall system statistics.
    """
    total_students = Student.query.filter_by(is_active=True).count()
    total_teachers = User.query.filter_by(role='teacher', is_active=True).count()
    total_subjects = Subject.query.filter_by(is_active=True).count()
    
    # Overall Attendance %
    overall_counts = get_overall_attendance_counts()
    overall_pct = calculate_attendance_percentage(
        overall_counts['present'],
        overall_counts['total'],
        overall_counts['leave']
    )

    # Students below 75% calculation
    students = Student.query.filter_by(is_active=True).all()
    below_75_count = 0
    
    DEPT_NAME_TO_CODE = {
        "Computer Science and Engineering": "CSE",
        "Civil Engineering": "CE",
        "Mechanical Engineering": "ME",
        "Electrical and Electronics Engineering": "EEE",
        "Electronics and Communication Engineering": "ECE",
        "Information Technology": "IT"
    }
    below_threshold = {code: 0 for code in DEPT_NAME_TO_CODE.values()}
    
    attendance_counts_by_student = get_attendance_counts_by_student()
        
    for std in students:
        counts = attendance_counts_by_student.get(std.student_id)
        if not counts:
            continue
        pct = calculate_attendance_percentage(counts['present'], counts['total'], counts['leave'])
        if pct < 75.0:
            below_75_count += 1
            if std.user and std.user.department:
                dept_name = std.user.department.name
                code = DEPT_NAME_TO_CODE.get(dept_name, dept_name)
                if code:
                    below_threshold[code] = below_threshold.get(code, 0) + 1

    # Monthly Trends (last 6 months overall)
    now = datetime.now()
    months = []
    for i in range(5, -1, -1):
        target_date = now - timedelta(days=i*30)
        months.append(target_date.strftime('%Y-%m'))

    # Get all active subjects
    active_subjects = Subject.query.filter_by(is_active=True).all()
    subject_ids = [s.subject_id for s in active_subjects]
    
    monthly_trend = []
    for month in months:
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
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_subjects': total_subjects,
        'overall_attendance_percentage': overall_pct,
        'students_below_75': below_75_count,
        'below_threshold': below_threshold,
        'monthly_trend': monthly_trend
    })


@admin_bp.route('/api/v1/admin/users', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_list_users():
    """
    GET /api/v1/admin/users
    Lists users with pagination. Optional role and query filters.
    """
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 20, type=int)
    role_filter = request.args.get('role', None)
    search_query = request.args.get('q', None)

    query = User.query.filter_by(is_active=True)

    if role_filter:
        query = query.filter_by(role=role_filter)
    if search_query:
        query = query.filter(
            (User.name.like(f"%{search_query}%")) | 
            (User.email.like(f"%{search_query}%"))
        )

    pagination = query.paginate(page=page, per_page=limit, error_out=False)
    
    user_list = []
    for u in pagination.items:
        d = u.to_dict()
        # Include student roll_number and semester details if applicable
        if u.role == 'student' and u.student_profile:
            d['roll_number'] = u.student_profile.roll_number
            d['semester'] = u.student_profile.semester
        user_list.append(d)

    return jsonify({
        'users': user_list,
        'page': pagination.page,
        'limit': pagination.per_page,
        'total_pages': pagination.pages,
        'total_items': pagination.total
    })


@admin_bp.route('/api/v1/admin/users', methods=['POST'])
@jwt_required()
@role_required('admin')
def api_create_user():
    """
    POST /api/v1/admin/users
    Creates a new user.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json() or {}

    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    role = data.get('role', '')
    dept_id = data.get('dept_id')

    if not name or not email or not password or not role:
        return jsonify({'msg': 'Name, email, password, and role are required'}), 400

    if role not in ['admin', 'teacher', 'student']:
        return jsonify({'msg': 'Invalid role'}), 400

    if not is_valid_email(email):
        return jsonify({'msg': 'Invalid email address'}), 400

    if not is_strong_password(password):
        return jsonify({'msg': 'Password must be at least 8 characters and contain both letters and numbers'}), 400

    # Check email duplicate
    if User.query.filter_by(email=email).first():
        return jsonify({'msg': 'Email address already exists'}), 400

    # Student specific fields
    roll_number = None
    semester = None
    if role == 'student':
        roll_number = data.get('roll_number', '').strip()
        semester = data.get('semester')
        if not roll_number or not semester:
            return jsonify({'msg': 'Roll number and semester are required for students'}), 400
        # Check roll duplicate
        if Student.query.filter_by(roll_number=roll_number).first():
            return jsonify({'msg': 'Roll number already exists'}), 400

    # Create user
    new_user = User(
        name=name,
        email=email,
        role=role,
        dept_id=dept_id if dept_id else None
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.flush()

    if role == 'student':
        new_student = Student(
            user_id=new_user.user_id,
            roll_number=roll_number,
            semester=int(semester)
        )
        db.session.add(new_student)
        db.session.flush()

    from app.utils.db import transaction
    with transaction():
        pass

    record_id = new_student.student_id if role == 'student' else new_user.user_id
    log_action(
        user_id=admin_id,
        action='CREATE_USER',
        table_name='students' if role == 'student' else 'users',
        record_id=record_id,
        detail=f"Created {role} user: {email}"
    )

    return jsonify({'msg': f'{role.capitalize()} user created successfully', 'user_id': new_user.user_id}), 201


@admin_bp.route('/api/v1/admin/users/<int:id>', methods=['PUT'])
@jwt_required()
@role_required('admin')
def api_update_user(id):
    """
    PUT /api/v1/admin/users/<id>
    Updates an existing user.
    """
    admin_id = int(get_jwt_identity())
    user = User.query.get_or_404(id)
    data = request.get_json() or {}

    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    dept_id = data.get('dept_id')

    old_user_val = str(user.to_dict())

    if name:
        user.name = name
    if email:
        if not is_valid_email(email):
            return jsonify({'msg': 'Invalid email address'}), 400
        existing = User.query.filter_by(email=email).first()
        if existing and existing.user_id != user.user_id:
            return jsonify({'msg': 'Email address already exists'}), 400
        user.email = email
    if password:
        if not is_strong_password(password):
            return jsonify({'msg': 'Password must be at least 8 characters and contain both letters and numbers'}), 400
        user.set_password(password)
    if dept_id is not None:
        user.dept_id = dept_id if dept_id else None

    # Handle Student updates
    if user.role == 'student' and user.student_profile:
        roll_number = data.get('roll_number', '').strip()
        semester = data.get('semester')
        if roll_number:
            existing_stud = Student.query.filter_by(roll_number=roll_number).first()
            if existing_stud and existing_stud.student_id != user.student_profile.student_id:
                return jsonify({'msg': 'Roll number already exists'}), 400
            user.student_profile.roll_number = roll_number
        if semester is not None:
            user.student_profile.semester = int(semester)

    from app.utils.db import transaction
    with transaction():
        pass

    log_action(
        user_id=admin_id,
        action='UPDATE_USER',
        table_name='users',
        record_id=user.user_id,
        old_value=old_user_val,
        new_value=str(user.to_dict()),
        detail=f"Updated user details for: {user.email}"
    )

    return jsonify({'msg': 'User updated successfully'})


@admin_bp.route('/api/v1/admin/users/<int:id>', methods=['DELETE'])
@jwt_required()
@role_required('admin')
def api_delete_user(id):
    """
    DELETE /api/v1/admin/users/<id>
    Soft deletes a user by setting is_active = False.
    """
    admin_id = int(get_jwt_identity())
    user = User.query.get_or_404(id)

    if user.user_id == admin_id:
        return jsonify({'msg': 'Cannot delete your own administrator account'}), 400

    old_val = str(user.to_dict())

    # Soft delete User
    user.is_active = False
    # Free up email for future registrations
    email_suffix = f"_deleted_{user.user_id}"
    max_email_len = 150 - len(email_suffix)
    user.email = f"{user.email[:max_email_len]}{email_suffix}"
    
    # Soft delete Student profile if applicable
    if user.role == 'student' and user.student_profile:
        user.student_profile.is_active = False
        # Free up roll number for future registrations
        roll_suffix = f"_d{user.student_profile.student_id}"
        max_roll_len = 20 - len(roll_suffix)
        user.student_profile.roll_number = f"{user.student_profile.roll_number[:max_roll_len]}{roll_suffix}"
        
        # Deactivate subject registrations
        for sub in user.student_profile.registered_subjects:
            sub.is_active = False
            
    # Soft delete teacher subject assignments if applicable
    if user.role == 'teacher':
        teacher_subjects = TeacherSubject.query.filter_by(teacher_id=user.user_id).all()
        for ts in teacher_subjects:
            ts.is_active = False

    from app.utils.db import transaction
    with transaction():
        pass

    log_action(
        user_id=admin_id,
        action='DELETE_USER',
        table_name='users',
        record_id=user.user_id,
        old_value=old_val,
        new_value=str(user.to_dict()),
        detail=f"Soft deleted user: {user.email}"
    )

    return jsonify({'msg': 'User soft-deleted successfully'})


@admin_bp.route('/api/v1/admin/departments', methods=['GET', 'POST'])
@jwt_required()
@role_required('admin')
def api_departments():
    """
    GET /api/v1/admin/departments -> List departments
    POST /api/v1/admin/departments -> Create department
    """
    admin_id = int(get_jwt_identity())
    if request.method == 'GET':
        depts = Department.query.filter_by(is_active=True).all()
        return jsonify([d.to_dict() for d in depts])
    
    # POST
    data = request.get_json() or {}
    name = data.get('name', '').strip()
    
    if not name:
        return jsonify({'msg': 'Department name is required'}), 400
        
    if Department.query.filter_by(name=name).first():
        return jsonify({'msg': 'Department name already exists'}), 400
        
    dept = Department(name=name)
    db.session.add(dept)
    from app.utils.db import transaction
    with transaction():
        pass
    
    log_action(
        user_id=admin_id,
        action='CREATE_DEPARTMENT',
        table_name='departments',
        record_id=dept.dept_id,
        detail=f"Created department: {name}"
    )
    
    return jsonify(dept.to_dict()), 201


@admin_bp.route('/api/v1/admin/subjects', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_list_subjects():
    """
    GET /api/v1/admin/subjects
    """
    subjects = Subject.query.filter_by(is_active=True).all()
    
    sub_list = []
    for s in subjects:
        d = s.to_dict()
        # Find assigned teacher names
        teachers = [ts.teacher.name for ts in s.assigned_teachers if ts.is_active and ts.teacher.is_active]
        d['teachers'] = teachers
        sub_list.append(d)
        
    return jsonify(sub_list)


@admin_bp.route('/api/v1/admin/subjects', methods=['POST'])
@jwt_required()
@role_required('admin')
def api_create_subject():
    """
    POST /api/v1/admin/subjects
    Creates a new subject and assigns a teacher if provided.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json() or {}

    code = data.get('subject_code', '').strip()
    name = data.get('subject_name', '').strip()
    dept_id = data.get('dept_id')
    semester = data.get('semester')
    total_weeks = data.get('total_weeks', 16)
    teacher_id = data.get('teacher_id')  # Optional teacher assignment

    if not code or not name:
        return jsonify({'msg': 'Subject code and subject name are required'}), 400

    try:
        semester_int = int(semester) if semester not in (None, '') else None
    except (TypeError, ValueError):
        return jsonify({'msg': 'Semester must be between 1 and 8'}), 400

    if semester_int is not None and (semester_int < 1 or semester_int > 8):
        return jsonify({'msg': 'Semester must be between 1 and 8'}), 400

    if Subject.query.filter_by(subject_code=code).first():
        return jsonify({'msg': 'Subject code already exists'}), 400

    new_sub = Subject(
        subject_code=code,
        subject_name=name,
        dept_id=dept_id if dept_id else None,
        semester=semester_int,
        total_weeks=int(total_weeks)
    )
    db.session.add(new_sub)
    db.session.flush()

    if teacher_id:
        try:
            teacher_id = int(teacher_id)
        except (TypeError, ValueError):
            return jsonify({'msg': 'Invalid teacher ID specified'}), 400

        teacher = User.query.get(teacher_id)
        if not teacher or teacher.role != 'teacher':
            return jsonify({'msg': 'Invalid teacher ID specified'}), 400

        is_valid, validation_msg = TeacherSubject.validate_teacher_semester_assignment(teacher.user_id, new_sub)
        if not is_valid:
            return jsonify({'msg': validation_msg}), 400

        assign = TeacherSubject(
            teacher_id=teacher.user_id,
            subject_id=new_sub.subject_id
        )
        db.session.add(assign)

    from app.utils.db import transaction
    with transaction():
        pass

    log_action(
        user_id=admin_id,
        action='CREATE_SUBJECT',
        table_name='subjects',
        record_id=new_sub.subject_id,
        detail=f"Created subject: {name} ({code})"
    )

    return jsonify(new_sub.to_dict()), 201


@admin_bp.route('/api/v1/admin/audit-logs', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_audit_logs():
    """
    GET /api/v1/admin/audit-logs
    Lists audit log items with page/limit and optional search filters.
    """
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 20, type=int)
    
    # Filters
    user_id = request.args.get('user_id', None, type=int)
    action = request.args.get('action', None)
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)

    query = AuditLog.query

    if user_id:
        query = query.filter_by(user_id=user_id)
    if action:
        query = query.filter_by(action=action)
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(AuditLog.timestamp >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d') + datetime.timedelta(days=1)
            query = query.filter(AuditLog.timestamp < end_dt)
        except ValueError:
            pass

    # Sort descending
    query = query.order_by(AuditLog.timestamp.desc())

    pagination = query.paginate(page=page, per_page=limit, error_out=False)
    
    return jsonify({
        'logs': [log.to_dict() for log in pagination.items],
        'page': pagination.page,
        'limit': pagination.per_page,
        'total_pages': pagination.pages,
        'total_items': pagination.total
    })


@admin_bp.route('/api/v1/admin/timetable', methods=['POST'])
@jwt_required()
@role_required('admin')
def api_create_timetable_slot():
    """
    POST /api/v1/admin/timetable
    Creates a new timetable slot with collision validation.
    """
    admin_id = int(get_jwt_identity())
    data = request.get_json() or {}

    subject_id = data.get('subject_id')
    day_of_week = data.get('day_of_week')
    start_time_str = data.get('start_time')
    end_time_str = data.get('end_time')

    if not subject_id or not day_of_week or not start_time_str or not end_time_str:
        return jsonify({'msg': 'Subject ID, day of week, start time, and end time are required'}), 400

    if day_of_week not in ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']:
        return jsonify({'msg': 'Invalid day of week'}), 400

    try:
        start_time = datetime.strptime(start_time_str, '%H:%M').time()
        end_time = datetime.strptime(end_time_str, '%H:%M').time()
    except ValueError:
        return jsonify({'msg': 'Invalid time format. Expected HH:MM'}), 400

    if start_time >= end_time:
        return jsonify({'msg': 'Start time must be before end time'}), 400

    # Collision check: (start_A < end_B) and (end_A > start_B)
    overlapping = Timetable.query.filter_by(
        subject_id=subject_id,
        day_of_week=day_of_week,
        is_active=True
    ).all()

    for slot in overlapping:
        if (start_time < slot.end_time) and (end_time > slot.start_time):
            return jsonify({'msg': f'Time conflict: Overlaps with existing slot {slot.start_time.strftime("%H:%M")}-{slot.end_time.strftime("%H:%M")}'}), 400

    # Check if the teacher(s) assigned to this subject have overlapping slots on the same day
    subject = Subject.query.get(subject_id)
    if not subject:
        return jsonify({'msg': 'Subject not found'}), 404

    teachers = [ts.teacher_id for ts in subject.assigned_teachers if ts.is_active]
    for teacher_id in teachers:
        teacher_slots = Timetable.query.join(Subject).join(TeacherSubject).filter(
            TeacherSubject.teacher_id == teacher_id,
            TeacherSubject.is_active == True,
            Timetable.day_of_week == day_of_week,
            Timetable.is_active == True
        ).all()
        for slot in teacher_slots:
            if (start_time < slot.end_time) and (end_time > slot.start_time):
                return jsonify({'msg': f'Teacher conflict: Teacher is already scheduled for subject {slot.subject.subject_name} at this time'}), 400

    new_slot = Timetable(
        subject_id=subject_id,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time
    )
    db.session.add(new_slot)
    from app.utils.db import transaction
    with transaction():
        pass

    log_action(
        user_id=admin_id,
        action='CREATE_TIMETABLE_SLOT',
        table_name='timetable',
        record_id=new_slot.slot_id,
        detail=f"Created timetable slot for subject {subject_id} on {day_of_week} ({start_time_str}-{end_time_str})"
    )

    return jsonify(new_slot.to_dict()), 201


@admin_bp.route('/api/v1/admin/department-stats', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_department_stats():
    """
    GET /api/v1/admin/department-stats
    Returns overall average attendance percentage per department.
    """
    from sqlalchemy import case, func
    from app.models.student import Department, Student
    from app.models.user import User
    from app.models.attendance import Attendance
    
    DEPT_NAME_TO_CODE = {
        "Computer Science and Engineering": "CSE",
        "Civil Engineering": "CE",
        "Mechanical Engineering": "ME",
        "Electrical and Electronics Engineering": "EEE",
        "Electronics and Communication Engineering": "ECE",
        "Information Technology": "IT"
    }
    
    results = db.session.query(
        Department.name,
        func.count(Attendance.attendance_id).label('total'),
        func.sum(case((Attendance.status == 'PRESENT', 1), else_=0)).label('present'),
        func.sum(case((Attendance.status == 'LEAVE', 1), else_=0)).label('leave')
    ).select_from(Department)\
     .join(User, User.dept_id == Department.dept_id)\
     .join(Student, Student.user_id == User.user_id)\
     .join(Attendance, Attendance.student_id == Student.student_id)\
     .filter(Department.is_active == True, User.is_active == True, Student.is_active == True, Attendance.status.in_(['PRESENT', 'ABSENT', 'LEAVE']))\
     .group_by(Department.name)\
     .all()
     
    results_dict = {row[0]: (row.total, row.present, row.leave) for row in results}
    
    all_depts = Department.query.filter_by(is_active=True).all()
    dept_stats = []
    
    for dept in all_depts:
        code = DEPT_NAME_TO_CODE.get(dept.name, dept.name)
        if dept.name in results_dict:
            total, present, leave = results_dict[dept.name]
            denominator = total - leave
            pct = round((present / denominator) * 100.0, 2) if denominator > 0 else 100.0
        else:
            pct = 100.0
            
        dept_stats.append({
            'dept_name': code,
            'avg_attendance_pct': pct,
            'avg': pct
        })
        
    return jsonify(dept_stats)


@admin_bp.route('/api/v1/admin/students/bulk-import', methods=['POST'])
@jwt_required()
@role_required('admin')
def api_bulk_import_students():
    """
    POST /api/v1/admin/students/bulk-import
    Onboards students via CSV upload within an all-or-nothing transaction.
    """
    import csv
    from io import StringIO
    from app.extensions import bcrypt
    
    if 'file' not in request.files:
        return jsonify({'msg': 'No file uploaded', 'errors': [{'row': 0, 'reason': 'No file uploaded'}]}), 400
        
    file = request.files['file']
    if not file.filename.endswith('.csv'):
        return jsonify({'msg': 'Invalid file format. Only CSV files allowed', 'errors': [{'row': 0, 'reason': 'Only CSV files allowed'}]}), 400
        
    file_content = file.read()
    if len(file_content) > 2 * 1024 * 1024:
        return jsonify({'msg': 'File too large', 'errors': [{'row': 0, 'reason': 'File exceeds 2MB limit'}]}), 413
        
    csv_data = file_content.decode('utf-8')
    f = StringIO(csv_data)
    reader = csv.DictReader(f)
    
    expected_headers = {'roll_number', 'name', 'email', 'department', 'semester'}
    if not reader.fieldnames or not expected_headers.issubset(set(reader.fieldnames)):
        return jsonify({
            'msg': 'Invalid CSV headers. Expected roll_number, name, email, department, semester',
            'errors': [{'row': 0, 'reason': 'Invalid CSV headers'}]
        }), 400
        
    rows = list(reader)
    errors = []
    
    # Pre-fetch departments
    depts = Department.query.filter_by(is_active=True).all()
    dept_map = {}
    DEPT_NAME_TO_CODE = {
        "Computer Science and Engineering": "CSE",
        "Civil Engineering": "CE",
        "Mechanical Engineering": "ME",
        "Electrical and Electronics Engineering": "EEE",
        "Electronics and Communication Engineering": "ECE",
        "Information Technology": "IT"
    }
    for d in depts:
        dept_map[d.name.lower()] = d.dept_id
        short_code = DEPT_NAME_TO_CODE.get(d.name)
        if short_code:
            dept_map[short_code.lower()] = d.dept_id
            
    csv_emails = set()
    csv_rolls = set()
    parsed_rows = []
    
    for idx, row in enumerate(rows, start=1):
        roll = row.get('roll_number', '').strip()
        name = row.get('name', '').strip()
        email = row.get('email', '').strip()
        dept_str = row.get('department', '').strip()
        sem_str = row.get('semester', '').strip()
        
        if not roll or not name or not email or not dept_str or not sem_str:
            errors.append({'row': idx, 'reason': 'Empty fields in row'})
            continue
            
        try:
            semester = int(sem_str)
            if semester < 1 or semester > 8:
                errors.append({'row': idx, 'reason': f"Invalid semester: '{sem_str}'. Must be 1-8"})
                continue
        except ValueError:
            errors.append({'row': idx, 'reason': f"Invalid semester value: '{sem_str}'"})
            continue
            
        if dept_str.lower() not in dept_map:
            errors.append({'row': idx, 'reason': f"Invalid department name or code: '{dept_str}'"})
            continue
        dept_id = dept_map[dept_str.lower()]
        
        if email.lower() in csv_emails:
            errors.append({'row': idx, 'reason': f"Duplicate email in CSV: '{email}'"})
            continue
        if roll.lower() in csv_rolls:
            errors.append({'row': idx, 'reason': f"Duplicate roll number in CSV: '{roll}'"})
            continue
            
        csv_emails.add(email.lower())
        csv_rolls.add(roll.lower())
        
        parsed_rows.append({
            'row': idx,
            'roll_number': roll,
            'name': name,
            'email': email,
            'dept_id': dept_id,
            'semester': semester
        })
        
    if errors:
        return jsonify({'inserted': 0, 'errors': errors}), 400
        
    # Check DB duplicates
    for parsed in parsed_rows:
        existing_user = User.query.filter_by(email=parsed['email']).first()
        if existing_user:
            errors.append({'row': parsed['row'], 'reason': f"Email already exists: '{parsed['email']}'"})
            
        existing_student = Student.query.filter_by(roll_number=parsed['roll_number']).first()
        if existing_student:
            errors.append({'row': parsed['row'], 'reason': f"Roll number already exists: '{parsed['roll_number']}'"})
            
    if errors:
        return jsonify({'inserted': 0, 'errors': errors}), 400
        
    try:
        default_pwd_hash = bcrypt.generate_password_hash("Student@123").decode('utf-8')
        for parsed in parsed_rows:
            new_user = User(
                name=parsed['name'],
                email=parsed['email'],
                password_hash=default_pwd_hash,
                role='student',
                dept_id=parsed['dept_id']
            )
            db.session.add(new_user)
            db.session.flush()
            
            new_student = Student(
                user_id=new_user.user_id,
                roll_number=parsed['roll_number'],
                semester=parsed['semester']
            )
            db.session.add(new_student)
            db.session.flush()
            
            # Register matching subjects
            from app.models.subject import Subject
            from app.models.student import StudentSubject
            matching_subjects = Subject.query.filter_by(dept_id=parsed['dept_id'], semester=parsed['semester'], is_active=True).all()
            for sub in matching_subjects:
                reg = StudentSubject(student_id=new_student.student_id, subject_id=sub.subject_id)
                db.session.add(reg)
                
        from app.utils.db import transaction
        with transaction():
            pass
        
        admin_id = int(get_jwt_identity())
        log_action(
            user_id=admin_id,
            action='BULK_IMPORT_STUDENTS',
            table_name='students',
            record_id=None,
            detail=f"Bulk imported {len(parsed_rows)} students successfully."
        )
        
        return jsonify({'inserted': len(parsed_rows), 'errors': []}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'inserted': 0, 'errors': [{'row': 0, 'reason': f"Database save error: {str(e)}"}]}), 500


# ═══════════════════════════════════════════════════════════════
# ADMIN DASHBOARD WIDGET ENDPOINTS
# ═══════════════════════════════════════════════════════════════

@admin_bp.route('/api/v1/admin/activity-feed', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_activity_feed():
    """
    GET /api/v1/admin/activity-feed
    Returns last 20 audit log entries with user info and relative timestamps.
    """
    from datetime import datetime
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(20).all()
    
    def time_ago(dt):
        if not dt:
            return 'just now'
        delta = datetime.utcnow() - dt
        if delta.days > 0:
            return f"{delta.days}d ago"
        hours = delta.seconds // 3600
        if hours > 0:
            return f"{hours}h ago"
        minutes = (delta.seconds // 60) % 60
        if minutes > 0:
            return f"{minutes}m ago"
        return "just now"
    
    feed = []
    for log in logs:
        feed.append({
            'user_name': log.user.name if log.user else 'System',
            'action': log.action,
            'detail': log.detail or f"Modified {log.table_name}",
            'timestamp': log.timestamp.isoformat() if log.timestamp else None,
            'time_ago': time_ago(log.timestamp)
        })
    
    return jsonify({'feed': feed})


@admin_bp.route('/api/v1/admin/attendance-heatmap', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_attendance_heatmap():
    """
    GET /api/v1/admin/attendance-heatmap
    Returns semester-wise (16 weeks) attendance heatmap by department.
    """
    from datetime import datetime, timedelta
    from sqlalchemy import case, func
    
    DEPT_NAME_TO_CODE = {
        "Computer Science and Engineering": "CSE",
        "Civil Engineering": "CE",
        "Mechanical Engineering": "ME",
        "Electrical and Electronics Engineering": "EEE",
        "Electronics and Communication Engineering": "ECE",
        "Information Technology": "IT"
    }
    
    # Get all active departments
    depts = Department.query.filter_by(is_active=True).all()
    departments = [{'id': d.dept_id, 'name': DEPT_NAME_TO_CODE.get(d.name, d.name)} for d in depts]
    
    weeks = list(range(1, 17))
    heatmap_data = {}
    
    # For each department and week, calculate average attendance %
    for dept in depts:
        dept_code = DEPT_NAME_TO_CODE.get(dept.name, dept.name)
        dept_data = []
        
        for week in weeks:
            # Get all students in this department
            students_in_dept = db.session.query(Student.student_id).join(User).filter(
                User.dept_id == dept.dept_id,
                Student.is_active == True,
                User.is_active == True
            ).all()
            student_ids = [s[0] for s in students_in_dept]
            
            if not student_ids:
                dept_data.append(0)
                continue
            
            # Estimate week dates (assuming semester started some weeks ago)
            # For now, use current week as reference
            today = datetime.now().date()
            week_start = today - timedelta(days=today.weekday()) - timedelta(weeks=16-week)
            week_end = week_start + timedelta(days=7)
            
            # Count attendance for this week and dept students
            counts = db.session.query(
                func.count(Attendance.attendance_id).label('total'),
                func.sum(case((Attendance.status == 'PRESENT', 1), else_=0)).label('present'),
                func.sum(case((Attendance.status == 'LEAVE', 1), else_=0)).label('leave')
            ).filter(
                Attendance.student_id.in_(student_ids),
                Attendance.date >= week_start,
                Attendance.date < week_end
            ).one()
            
            if counts.total and counts.total > 0:
                pct = round((counts.present / (counts.total - (counts.leave or 0))) * 100.0, 2) if (counts.total - (counts.leave or 0)) > 0 else 0
            else:
                pct = 0
            
            dept_data.append(pct)
        
        heatmap_data[dept_code] = dept_data
    
    return jsonify({
        'departments': departments,
        'weeks': weeks,
        'data': heatmap_data
    })


@admin_bp.route('/api/v1/admin/top-absentees', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_top_absentees():
    """
    GET /api/v1/admin/top-absentees
    Returns top 10 students with lowest overall attendance %.
    Must have attended at least 10 classes.
    """
    students = Student.query.filter_by(is_active=True).all()
    attendance_counts = get_attendance_counts_by_student()
    
    student_percs = []
    for student in students:
        counts = attendance_counts.get(student.student_id, {'total': 0, 'present': 0, 'leave': 0})
        if counts['total'] >= 10:  # Minimum 10 classes attended
            pct = calculate_attendance_percentage(counts['present'], counts['total'], counts['leave'])
            student_percs.append({
                'student_id': student.student_id,
                'name': student.user.name if student.user else 'Unknown',
                'roll': student.roll_number,
                'dept': student.user.department.name if student.user and student.user.department else 'N/A',
                'semester': student.semester,
                'avg_pct': pct
            })
    
    # Sort by percentage ascending and take top 10
    student_percs.sort(key=lambda x: x['avg_pct'])
    top_10 = student_percs[:10]
    
    # Add rank
    for idx, student in enumerate(top_10, start=1):
        student['rank'] = idx
    
    return jsonify({'absentees': top_10})


@admin_bp.route('/api/v1/admin/subject-health', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_subject_health():
    """
    GET /api/v1/admin/subject-health
    Returns health scores for all subjects.
    Health score = average attendance % across all students in the subject.
    """
    subjects = Subject.query.filter_by(is_active=True).all()
    health_data = []
    
    attendance_by_subject = get_attendance_counts_for_subjects([s.subject_id for s in subjects])
    
    for subject in subjects:
        # Get teacher name
        teacher_names = [ts.teacher.name for ts in subject.assigned_teachers if ts.is_active and ts.teacher.is_active]
        teacher_name = teacher_names[0] if teacher_names else 'Unassigned'
        
        # Get attendance counts for this subject
        counts = attendance_by_subject.get(subject.subject_id, {'total': 0, 'present': 0, 'leave': 0})
        health_score = calculate_attendance_percentage(counts['present'], counts['total'], counts['leave'])
        
        # Count students below 75%
        registrations = StudentSubject.query.filter_by(subject_id=subject.subject_id, is_active=True).all()
        total_students = len(registrations)
        
        attendance_by_student_subj = get_attendance_counts_by_student_for_subject(subject.subject_id)
        below_75_count = 0
        for reg in registrations:
            counts_std = attendance_by_student_subj.get(reg.student_id, {'total': 0, 'present': 0, 'leave': 0})
            pct = calculate_attendance_percentage(counts_std['present'], counts_std['total'], counts_std['leave'])
            if pct < 75.0:
                below_75_count += 1
        
        health_data.append({
            'subject_name': subject.subject_name,
            'subject_code': subject.subject_code,
            'teacher_name': teacher_name,
            'health_score': health_score,
            'below_threshold_count': below_75_count,
            'total_students': total_students
        })
    
    return jsonify({'subjects': health_data})


@admin_bp.route('/api/v1/admin/system-health', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_system_health():
    """
    GET /api/v1/admin/system-health
    Returns system health metrics: DB status, scheduler, email logs, etc.
    """
    import psutil
    from datetime import datetime
    
    # DB status - simple check
    try:
        db.session.execute('SELECT 1')
        db_status = 'connected'
    except Exception:
        db_status = 'disconnected'
    
    # Scheduler status - we'll assume it's running if no recent errors
    scheduler_running = True
    
    # Email counts from audit log
    last_email_log = AuditLog.query.filter(AuditLog.action.like('%EMAIL%')).order_by(
        AuditLog.timestamp.desc()).first()
    last_email_sent = last_email_log.timestamp.strftime('%Y-%m-%d %H:%M') if last_email_log else 'Never'
    
    # Count emails this month
    from datetime import datetime, timedelta
    now = datetime.now()
    month_start = datetime(now.year, now.month, 1)
    emails_this_month = AuditLog.query.filter(
        AuditLog.action.like('%EMAIL%'),
        AuditLog.timestamp >= month_start
    ).count()
    
    # Total audit logs
    total_audit_logs = AuditLog.query.count()
    
    # Uptime - system start time (from first audit log or default)
    first_log = AuditLog.query.order_by(AuditLog.timestamp.asc()).first()
    uptime_since = first_log.timestamp.strftime('%Y-%m-%d') if first_log else '2024-01-15'
    
    return jsonify({
        'db_status': db_status,
        'scheduler_running': scheduler_running,
        'last_email_sent': last_email_sent,
        'emails_this_month': emails_this_month,
        'total_audit_logs': total_audit_logs,
        'uptime_since': uptime_since
    })


@admin_bp.route('/api/v1/admin/attendance-distribution', methods=['GET'])
@jwt_required()
@role_required('admin')
def api_attendance_distribution():
    """
    GET /api/v1/admin/attendance-distribution
    Returns doughnut chart data: present, absent, leave counts.
    """
    overall_counts = get_overall_attendance_counts()
    
    total = overall_counts['total']
    if total == 0:
        return jsonify({
            'present': 0,
            'absent': 0,
            'leave': 0,
            'total': 0,
            'overall_percentage': 0
        })
    
    present = overall_counts['present']
    absent = overall_counts['absent']
    leave = overall_counts['leave']
    
    # Overall % = present / (total - leave)
    overall_pct = calculate_attendance_percentage(present, total, leave)
    
    return jsonify({
        'present': present,
        'absent': absent,
        'leave': leave,
        'total': total,
        'overall_percentage': overall_pct
    })

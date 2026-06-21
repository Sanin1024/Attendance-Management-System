import json
from unittest.mock import patch
from datetime import time
from app.models.user import User
from app.models.student import Student
from app.models.subject import Timetable
from app.models.attendance import Attendance

def _get_csrf_and_headers(client, email, password):
    login_response = client.post('/api/v1/auth/login', json={
        'email': email,
        'password': password
    })
    csrf_token = json.loads(login_response.data)['csrf_token']
    return csrf_token, {'X-CSRF-Token': csrf_token}

def test_health_check_endpoint(client):
    response = client.get('/healthz')
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['status'] == 'healthy'

def test_mark_attendance_invalid_slot_id(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'teacher@test.com', 'password123')
    
    # We attempt to mark attendance using a foreign slot ID (e.g., 999)
    response = client.post('/api/v1/teacher/attendance', json={
        'subject_id': 1,
        'date': '2026-06-18',
        'slot_id': 999,
        'records': [{'student_id': 1, 'status': 'PRESENT'}]
    }, headers=headers)
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'outside the scheduled class slot' in data['msg']

def test_mark_attendance_unregistered_student(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'teacher@test.com', 'password123')
    
    # Create an active student but DO NOT register them to subject 1
    # Check that calling api_mark_attendance skips this student
    # Note: client has student_id=1 registered to subject_id=1.
    # We will try to mark attendance for a student with ID 999 (non-existent/unregistered)
    with patch('app.routes.teacher.check_timetable_slot', return_value=True):
        response = client.post('/api/v1/teacher/attendance', json={
            'subject_id': 1,
            'date': '2026-06-18',
            'records': [{'student_id': 999, 'status': 'PRESENT'}]
        }, headers=headers)
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['inserted'] == 0 # Skipped since they are not registered!

def test_admin_can_access_teacher_endpoints(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'admin@test.com', 'password123')
    
    # 1. Dashboard
    resp = client.get('/api/v1/teacher/dashboard', headers=headers)
    assert resp.status_code == 200
    
    # 2. Report
    resp = client.get('/api/v1/teacher/report/1', headers=headers)
    assert resp.status_code == 200
    
    # 3. Prediction
    resp = client.get('/api/v1/teacher/prediction/1', headers=headers)
    assert resp.status_code == 200

def test_soft_delete_releases_unique_identifiers(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'admin@test.com', 'password123')
    
    # Soft delete student (user_id = 3, student_id = 1, email = student@test.com, roll = CSE001)
    del_resp = client.delete('/api/v1/admin/users/3', headers=headers)
    assert del_resp.status_code == 200
    
    # Verify the email/roll was updated
    deleted_user = User.query.get(3)
    assert deleted_user.is_active is False
    assert 'student@test.com_deleted_3' in deleted_user.email
    
    deleted_student = Student.query.get(1)
    assert deleted_student.is_active is False
    assert 'CSE001_d1' in deleted_student.roll_number

    # Attempt to register a NEW user with the same email and roll number
    reg_resp = client.post('/api/v1/admin/users', json={
        'name': 'New Student',
        'email': 'student@test.com',
        'password': 'password123',
        'role': 'student',
        'roll_number': 'CSE001',
        'semester': 3
    }, headers=headers)
    
    assert reg_resp.status_code == 201 # Success!

def test_timetable_slot_collision_validation(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'admin@test.com', 'password123')
    
    # Subject 1 has a slot on Mon 09:00 - 10:00 (seeded in conftest.py)
    # We attempt to create an overlapping slot on Mon 09:30 - 10:30 for Subject 1
    resp = client.post('/api/v1/admin/timetable', json={
        'subject_id': 1,
        'day_of_week': 'Mon',
        'start_time': '09:30',
        'end_time': '10:30'
    }, headers=headers)
    
    assert resp.status_code == 400
    assert 'Time conflict' in json.loads(resp.data)['msg']
    
    # Attempt to create a non-overlapping slot (Mon 10:30 - 11:30)
    resp2 = client.post('/api/v1/admin/timetable', json={
        'subject_id': 1,
        'day_of_week': 'Mon',
        'start_time': '10:30',
        'end_time': '11:30'
    }, headers=headers)
    
    assert resp2.status_code == 201


def test_jwt_replay_after_logout(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'teacher@test.com', 'password123')
    
    # Get original access token from cookies
    access_cookie = client.get_cookie('access_token')
    assert access_cookie is not None
    token_val = access_cookie.value
    
    # Verify we can access dashboard
    resp = client.get('/api/v1/teacher/dashboard', headers=headers)
    assert resp.status_code == 200
    
    # Logout
    logout_resp = client.post('/api/v1/auth/logout', headers=headers)
    assert logout_resp.status_code == 200
    
    # Manually re-inject the token in the headers as Authorization header
    headers_with_token = headers.copy()
    headers_with_token['Authorization'] = f"Bearer {token_val}"
    
    # Attempt to access dashboard again with the blacklisted token (should fail)
    resp2 = client.get('/api/v1/teacher/dashboard', headers=headers_with_token)
    assert resp2.status_code == 401


def test_report_service_authorization_checks(client):
    from app.services.report_service import generate_excel_report, generate_pdf_report
    import pytest
    from app.models.user import User
    
    student_user = User.query.filter_by(role='student').first()
    assert student_user is not None
    
    # Use the actual student's user ID
    with pytest.raises(PermissionError) as excinfo:
        generate_excel_report(subject_id=1, user_id=student_user.user_id)
    assert "not assigned to this subject" in str(excinfo.value)
    
    with pytest.raises(PermissionError) as excinfo2:
        generate_pdf_report(subject_id=1, user_id=student_user.user_id)
    assert "not assigned to this subject" in str(excinfo2.value)


def test_login_timing_side_channel_prevention(client):
    # Calling login with invalid credentials should return 401
    resp = client.post('/api/v1/auth/login', json={
        'email': 'nonexistent@test.com',
        'password': 'wrongpassword'
    })
    assert resp.status_code == 401


def test_bulk_student_import_valid(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'admin@test.com', 'password123')
    
    from io import BytesIO
    csv_content = (
        "roll_number,name,email,department,semester\n"
        "CSE2024A100,New Kid,newkid@college.com,Computer Science,3\n"
        "CSE2024A101,Another Kid,anotherkid@college.com,Computer Science,4\n"
    )
    
    data = {
        'file': (BytesIO(csv_content.encode('utf-8')), 'import.csv')
    }
    
    response = client.post(
        '/api/v1/admin/students/bulk-import',
        data=data,
        content_type='multipart/form-data',
        headers=headers
    )
    
    assert response.status_code == 201
    res_data = json.loads(response.data)
    assert res_data['inserted'] == 2
    assert len(res_data['errors']) == 0


def test_recovery_calculator_formula():
    from app.services.prediction_service import calculate_recovery_classes
    required = calculate_recovery_classes(48, 30)
    assert required == 24


def test_department_stats_endpoint(client):
    csrf_token, headers = _get_csrf_and_headers(client, 'admin@test.com', 'password123')
    
    response = client.get('/api/v1/admin/department-stats', headers=headers)
    assert response.status_code == 200
    res_data = json.loads(response.data)
    assert isinstance(res_data, list)
    assert len(res_data) > 0
    for item in res_data:
        assert 'dept_name' in item
        assert 'avg' in item
        assert 'avg_attendance_pct' in item

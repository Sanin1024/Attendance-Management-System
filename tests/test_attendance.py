import json
from io import BytesIO
from unittest.mock import patch
from app.models.attendance import Attendance

def test_mark_attendance_success(client):
    # Log in as teacher
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    
    # Fetch CSRF token from login JSON response body
    csrf_token = json.loads(login_response.data)['csrf_token']

    with patch('app.routes.teacher.check_timetable_slot', return_value=True):
        response = client.post('/api/v1/teacher/attendance', json={
            'subject_id': 1,
            'date': '2026-06-18',
            'records': [{'student_id': 1, 'status': 'PRESENT'}]
        }, headers={'X-CSRF-Token': csrf_token})
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['inserted'] == 1
    assert data['updated'] == 0

    # Verify database record
    att = Attendance.query.filter_by(student_id=1, subject_id=1, date='2026-06-18').first()
    assert att is not None
    assert att.status == 'PRESENT'


def test_mark_attendance_outside_timetable(client):
    # Log in as teacher
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    csrf_token = json.loads(login_response.data)['csrf_token']

    # Mock timetable slot check to fail (outside class window)
    with patch('app.routes.teacher.check_timetable_slot', return_value=False):
        response = client.post('/api/v1/teacher/attendance', json={
            'subject_id': 1,
            'date': '2026-06-18',
            'records': [{'student_id': 1, 'status': 'PRESENT'}]
        }, headers={'X-CSRF-Token': csrf_token})
        
        assert response.status_code == 400
        assert 'outside the scheduled class slot' in json.loads(response.data)['msg']


def test_mark_attendance_duplicate_updates(client):
    # Log in as teacher
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    csrf_token = json.loads(login_response.data)['csrf_token']

    with patch('app.routes.teacher.check_timetable_slot', return_value=True):
        # Mark once as PRESENT
        client.post('/api/v1/teacher/attendance', json={
            'subject_id': 1,
            'date': '2026-06-18',
            'records': [{'student_id': 1, 'status': 'PRESENT'}]
        }, headers={'X-CSRF-Token': csrf_token})

        # Mark again as LEAVE
        response = client.post('/api/v1/teacher/attendance', json={
            'subject_id': 1,
            'date': '2026-06-18',
            'records': [{'student_id': 1, 'status': 'LEAVE'}]
        }, headers={'X-CSRF-Token': csrf_token})

    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['inserted'] == 0
    assert data['updated'] == 1

    # Verify status changed in DB
    att = Attendance.query.filter_by(student_id=1, subject_id=1, date='2026-06-18').first()
    assert att.status == 'LEAVE'


def test_bulk_upload_valid_csv(client):
    # Log in as teacher
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    csrf_token = json.loads(login_response.data)['csrf_token']

    # Create CSV contents
    csv_content = b"roll_number,date,status\nCSE001,2026-06-18,PRESENT\n"
    data = {
        'subject_id': 1,
        'file': (BytesIO(csv_content), 'test.csv')
    }

    response = client.post(
        '/api/v1/teacher/attendance/bulk',
        data=data,
        content_type='multipart/form-data',
        headers={'X-CSRF-Token': csrf_token}
    )
    assert response.status_code == 200
    res_data = json.loads(response.data)
    assert res_data['inserted'] == 1


def test_bulk_upload_invalid_rows(client):
    # Log in as teacher
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    csrf_token = json.loads(login_response.data)['csrf_token']

    # CSV with invalid status "LATE" (no longer supported) or nonexistent student
    csv_content = b"roll_number,date,status\nINVALID_ROLL,2026-06-18,PRESENT\n"
    data = {
        'subject_id': 1,
        'file': (BytesIO(csv_content), 'test.csv')
    }

    response = client.post(
        '/api/v1/teacher/attendance/bulk',
        data=data,
        content_type='multipart/form-data',
        headers={'X-CSRF-Token': csrf_token}
    )
    assert response.status_code == 400
    res_data = json.loads(response.data)
    assert len(res_data['errors']) > 0
    assert 'Unknown or inactive' in res_data['errors'][0]['reason']


def test_bulk_upload_exceeds_row_limit(client):
    login_response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert login_response.status_code == 200
    csrf_token = json.loads(login_response.data)['csrf_token']

    # Generate CSV with 501 data rows
    csv_lines = ["roll_number,date,status"]
    for i in range(501):
        csv_lines.append(f"CSE001,2026-06-18,PRESENT")
    csv_content = "\n".join(csv_lines).encode('utf-8')

    data = {
        'subject_id': 1,
        'file': (BytesIO(csv_content), 'test.csv')
    }

    response = client.post(
        '/api/v1/teacher/attendance/bulk',
        data=data,
        content_type='multipart/form-data',
        headers={'X-CSRF-Token': csrf_token}
    )
    # Rejects >500 rows and returns HTTP 413 "File too large"
    assert response.status_code == 413
    assert 'File too large' in json.loads(response.data)['msg']

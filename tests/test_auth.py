import json
from datetime import datetime, timedelta

from app.extensions import db
from app.extensions import bg_scheduler
from app.models.audit_log import AuditLog
from app.models.user import OTPToken, User

def test_login_success(client):
    # Perform login
    response = client.post('/api/v1/auth/login', json={
        'email': 'admin@test.com',
        'password': 'password123'
    })
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['role'] == 'admin'
    assert 'csrf_token' in data

    # Check cookies from Set-Cookie headers
    set_cookies = response.headers.getlist('Set-Cookie')
    cookie_names = [c.split('=')[0].strip() for c in set_cookies]
    assert 'access_token' in cookie_names
    assert 'refresh_token' in cookie_names
    assert 'csrf_token' in cookie_names


def test_web_app_does_not_start_scheduler_by_default(app):
    assert app.config.get('ENABLE_SCHEDULER') is False
    assert bg_scheduler.running is False


def test_login_wrong_password(client):
    response = client.post('/api/v1/auth/login', json={
        'email': 'admin@test.com',
        'password': 'wrongpassword'
    })
    assert response.status_code == 401
    data = json.loads(response.data)
    assert 'Invalid' in data['msg']


def test_login_nonexistent_user(client):
    response = client.post('/api/v1/auth/login', json={
        'email': 'nonexistent@test.com',
        'password': 'password123'
    })
    assert response.status_code == 401
    data = json.loads(response.data)
    assert 'Invalid' in data['msg']


def test_forgot_password_enforces_ip_rate_limit(app, client):
    app.config['OTP_MAX_REQUESTS_PER_IP_HOUR'] = 2

    for _ in range(2):
        response = client.post(
            '/api/v1/auth/forgot-password',
            json={'email': 'unknown@test.com'},
            headers={'X-Forwarded-For': '203.0.113.10'}
        )
        assert response.status_code == 200

    response = client.post(
        '/api/v1/auth/forgot-password',
        json={'email': 'another@test.com'},
        headers={'X-Forwarded-For': '203.0.113.10'}
    )

    assert response.status_code == 429
    assert 'Too many password reset requests' in json.loads(response.data)['msg']

    throttled_log = AuditLog.query.filter_by(
        action='FORGOT_PASSWORD_THROTTLED',
        ip_address='203.0.113.10'
    ).first()
    assert throttled_log is not None


def test_forgot_password_enforces_account_cooldown(app, client):
    app.config['OTP_REQUEST_COOLDOWN_SECONDS'] = 120

    response = client.post('/api/v1/auth/forgot-password', json={'email': 'teacher@test.com'})
    assert response.status_code == 200
    assert OTPToken.query.join(User).filter(User.email == 'teacher@test.com').count() == 1

    response = client.post('/api/v1/auth/forgot-password', json={'email': 'teacher@test.com'})

    assert response.status_code == 200
    assert json.loads(response.data)['msg'] == 'If the email exists, an OTP has been sent.'
    assert OTPToken.query.join(User).filter(User.email == 'teacher@test.com').count() == 1

    throttled_log = AuditLog.query.filter_by(action='FORGOT_PASSWORD_THROTTLED').first()
    assert throttled_log is not None
    assert 'cooldown' in throttled_log.detail


def test_forgot_password_enforces_account_hourly_limit(app, client):
    app.config['OTP_MAX_REQUESTS_PER_ACCOUNT_HOUR'] = 3
    user = User.query.filter_by(email='student@test.com').first()
    now = datetime.utcnow()

    for i in range(3):
        db.session.add(OTPToken(
            user_id=user.user_id,
            otp_code=f'11111{i}',
            expires_at=now - timedelta(minutes=5 + i)
        ))
    db.session.commit()

    response = client.post('/api/v1/auth/forgot-password', json={'email': 'student@test.com'})

    assert response.status_code == 200
    assert OTPToken.query.filter_by(user_id=user.user_id).count() == 3

    throttled_log = AuditLog.query.filter_by(action='FORGOT_PASSWORD_THROTTLED').first()
    assert throttled_log is not None
    assert 'hourly_limit' in throttled_log.detail


def test_token_refresh(client):
    # Log in to set refresh cookie
    response = client.post('/api/v1/auth/login', json={
        'email': 'admin@test.com',
        'password': 'password123'
    })
    assert response.status_code == 200
    
    # Post to refresh
    response = client.post('/api/v1/auth/refresh')
    assert response.status_code == 200
    
    set_cookies = response.headers.getlist('Set-Cookie')
    cookie_names = [c.split('=')[0].strip() for c in set_cookies]
    assert 'access_token' in cookie_names


def test_access_denied_wrong_role(app, client):
    # Log in as teacher
    response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert response.status_code == 200

    # Try to access admin dashboard statistics endpoint (requires admin)
    response = client.get('/api/v1/admin/dashboard-stats')
    assert response.status_code == 403


def test_csrf_token_required_on_post(app, client):
    # Log in as teacher to set cookies
    response = client.post('/api/v1/auth/login', json={
        'email': 'teacher@test.com',
        'password': 'password123'
    })
    assert response.status_code == 200
    
    # Make a post request WITHOUT CSRF header
    response = client.post('/api/v1/teacher/attendance', json={
        'subject_id': 1,
        'date': '2026-06-18',
        'records': [{'student_id': 1, 'status': 'PRESENT'}]
    })
    # Should fail due to missing CSRF token (since CSRF is checked in app.before_request)
    assert response.status_code == 403
    assert 'Missing CSRF Token' in json.loads(response.data)['msg']

    # Make post request with INVALID CSRF header
    response = client.post('/api/v1/teacher/attendance', json={
        'subject_id': 1,
        'date': '2026-06-18',
        'records': [{'student_id': 1, 'status': 'PRESENT'}]
    }, headers={'X-CSRF-Token': 'invalid-token'})
    assert response.status_code == 403
    assert 'Invalid CSRF Token' in json.loads(response.data)['msg']


def test_login_rate_limiting(app, client):
    from app.extensions import limiter
    limiter.enabled = True
    try:
        for _ in range(5):
            response = client.post('/api/v1/auth/login', json={
                'email': 'admin@test.com',
                'password': 'wrongpassword'
            })
            assert response.status_code == 401
        
        response = client.post('/api/v1/auth/login', json={
            'email': 'admin@test.com',
            'password': 'wrongpassword'
        })
        assert response.status_code == 429
    finally:
        limiter.enabled = False


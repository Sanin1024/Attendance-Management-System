import secrets
from datetime import datetime, timedelta
from threading import Thread
from flask import Blueprint, current_app, request, jsonify, render_template, make_response
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required,
    get_jwt_identity, set_access_cookies, set_refresh_cookies,
    unset_jwt_cookies, get_jwt
)
from flask_wtf.csrf import generate_csrf
from flask_mail import Message
from app.extensions import db, mail, limiter, bcrypt
from app.models.audit_log import AuditLog
from app.models.user import User, OTPToken, TokenBlocklist
from app.utils.audit import log_action
from app.utils.validators import is_valid_email, is_strong_password

auth_bp = Blueprint('auth', __name__)

FORGOT_PASSWORD_RESPONSE = {'msg': 'If the email exists, an OTP has been sent.'}

def send_async_email(app, msg):
    with app.app_context():
        try:
            mail.send(msg)
        except Exception as e:
            app.logger.error(f"Failed to send async email: {str(e)}")


def _client_ip():
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip and ',' in ip:
        ip = ip.split(',')[0].strip()
    return ip


def _otp_created_after(cutoff):
    expiry_minutes = current_app.config.get('OTP_EXPIRY_MINUTES', 10)
    return OTPToken.expires_at >= cutoff + timedelta(minutes=expiry_minutes)


def _too_many_ip_forgot_password_requests(ip, now):
    if not ip:
        return False

    window_start = now - timedelta(hours=1)
    max_requests = current_app.config.get('OTP_MAX_REQUESTS_PER_IP_HOUR', 10)

    request_count = AuditLog.query.filter(
        AuditLog.action == 'FORGOT_PASSWORD_REQUEST',
        AuditLog.ip_address == ip,
        AuditLog.timestamp >= window_start
    ).count()

    return request_count >= max_requests


def _account_otp_request_block_reason(user_id, now):
    cooldown_seconds = current_app.config.get('OTP_REQUEST_COOLDOWN_SECONDS', 120)
    max_account_requests = current_app.config.get('OTP_MAX_REQUESTS_PER_ACCOUNT_HOUR', 3)

    cooldown_cutoff = now - timedelta(seconds=cooldown_seconds)
    recent_otp = OTPToken.query.filter_by(user_id=user_id).filter(
        _otp_created_after(cooldown_cutoff)
    ).first()
    if recent_otp:
        return 'cooldown'

    hourly_cutoff = now - timedelta(hours=1)
    hourly_count = OTPToken.query.filter_by(user_id=user_id).filter(
        _otp_created_after(hourly_cutoff)
    ).count()
    if hourly_count >= max_account_requests:
        return 'hourly_limit'

    return None

@auth_bp.route('/login', methods=['GET'])
def render_login():
    """Renders the login UI page."""
    return render_template('login.html')


@auth_bp.route('/api/v1/auth/login', methods=['POST'])
@limiter.limit("5 per minute; 30 per hour")
def api_login():
    """
    POST /api/v1/auth/login
    Authenticates user, sets JWT access/refresh tokens in HttpOnly cookies,
    and returns a CSRF token in a javascript-readable cookie.
    """
    data = request.get_json() or {}
    email = data.get('email', '').strip()
    password = data.get('password', '')

    if not email or not password:
        return jsonify({'msg': 'Email and password are required'}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    
    # Audit log IP
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip and ',' in ip:
        ip = ip.split(',')[0].strip()

    if not user:
        # Perform a dummy check_password hash evaluation to prevent timing side-channel email enumeration
        bcrypt.check_password_hash("$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW", password)
        log_action(
            user_id=None,
            action='LOGIN_FAILURE',
            detail=f"Failed login attempt for email: {email}",
            ip=ip
        )
        return jsonify({'msg': 'Invalid email or password'}), 401

    if not user.check_password(password):
        log_action(
            user_id=user.user_id,
            action='LOGIN_FAILURE',
            detail=f"Failed login attempt for email: {email}",
            ip=ip
        )
        return jsonify({'msg': 'Invalid email or password'}), 401

    # Login Success
    additional_claims = {
        'role': user.role,
        'user_id': user.user_id,
        'session_version': user.session_version
    }
    access_token = create_access_token(identity=str(user.user_id), additional_claims=additional_claims)
    refresh_token = create_refresh_token(identity=str(user.user_id), additional_claims=additional_claims)

    # Generate CSRF token using Flask-WTF
    csrf_token = generate_csrf()

    response = make_response(jsonify({
        'msg': 'Login successful',
        'role': user.role,
        'name': user.name,
        'csrf_token': csrf_token
    }))

    # Set JWT Cookies
    set_access_cookies(response, access_token)
    set_refresh_cookies(response, refresh_token)

    # Set CSRF Cookie (readable by frontend JS)
    response.set_cookie(
        'csrf_token',
        csrf_token,
        secure=False,  # Set True in production (HTTPS)
        httponly=False, # Must be readable by client JS
        samesite='Lax'
    )

    log_action(
        user_id=user.user_id,
        action='LOGIN_SUCCESS',
        detail=f"User {user.email} logged in successfully",
        ip=ip
    )

    return response


@auth_bp.route('/api/v1/auth/logout', methods=['POST'])
@jwt_required(optional=True)
def api_logout():
    """
    POST /api/v1/auth/logout
    Clears JWT tokens and CSRF token cookies.
    """
    identity = get_jwt_identity()
    user_id = int(identity) if identity else None

    # Revoke current token if valid
    payload = get_jwt()
    if payload:
        jti = payload.get("jti")
        if jti:
            db.session.add(TokenBlocklist(jti=jti))
            
    # Also attempt to revoke refresh token from cookie
    refresh_token = request.cookies.get('refresh_token')
    if refresh_token:
        try:
            from flask_jwt_extended import decode_token
            decoded = decode_token(refresh_token)
            refresh_jti = decoded.get('jti')
            if refresh_jti:
                db.session.add(TokenBlocklist(jti=refresh_jti))
        except Exception:
            pass

    from app.utils.db import transaction
    with transaction():
        pass

    response = make_response(jsonify({'msg': 'Logout successful'}))
    unset_jwt_cookies(response)
    response.delete_cookie('csrf_token')

    if user_id:
        log_action(
            user_id=user_id,
            action='LOGOUT',
            detail="User logged out successfully"
        )
    return response


@auth_bp.route('/api/v1/auth/refresh', methods=['POST'])
@jwt_required(refresh=True)
def api_refresh():
    """
    POST /api/v1/auth/refresh
    Generates a new access token using a valid refresh token.
    """
    identity = get_jwt_identity()
    claims = get_jwt()
    
    additional_claims = {
        'role': claims.get('role'),
        'user_id': int(identity),
        'session_version': claims.get('session_version')
    }
    
    new_access_token = create_access_token(identity=identity, additional_claims=additional_claims)
    
    response = make_response(jsonify({'msg': 'Token refreshed'}))
    set_access_cookies(response, new_access_token)
    return response


@auth_bp.route('/api/v1/auth/forgot-password', methods=['POST'])
def api_forgot_password():
    """
    POST /api/v1/auth/forgot-password
    Sends a 6-digit OTP code to the requested email.
    """
    data = request.get_json() or {}
    email = data.get('email', '').strip()
    now = datetime.utcnow()
    ip = _client_ip()

    if not email or not is_valid_email(email):
        return jsonify({'msg': 'Valid email is required'}), 400

    if _too_many_ip_forgot_password_requests(ip, now):
        log_action(
            user_id=None,
            action='FORGOT_PASSWORD_THROTTLED',
            detail="Forgot password request blocked by IP rate limit.",
            ip=ip
        )
        return jsonify({'msg': 'Too many password reset requests. Please try again later.'}), 429

    user = User.query.filter_by(email=email, is_active=True).first()
    if not user:
        log_action(
            user_id=None,
            action='FORGOT_PASSWORD_REQUEST',
            detail="Forgot password request received for an unknown or inactive account.",
            ip=ip
        )
        # Avoid user enumeration by returning 200 even if email doesn't exist
        return jsonify(FORGOT_PASSWORD_RESPONSE), 200

    block_reason = _account_otp_request_block_reason(user.user_id, now)
    if block_reason:
        log_action(
            user_id=user.user_id,
            action='FORGOT_PASSWORD_THROTTLED',
            detail=f"Forgot password OTP request suppressed by account {block_reason}.",
            ip=ip
        )
        # Preserve the same public response to avoid account enumeration.
        return jsonify(FORGOT_PASSWORD_RESPONSE), 200

    # Generate 6-digit code using CSPRNG
    otp_code = f"{secrets.SystemRandom().randint(100000, 999999)}"
    expires_at = now + timedelta(minutes=current_app.config.get('OTP_EXPIRY_MINUTES', 10))

    # Save token
    otp = OTPToken(
        user_id=user.user_id,
        otp_code=otp_code,
        expires_at=expires_at
    )
    db.session.add(otp)
    
    from app.utils.db import transaction
    with transaction():
        pass

    # Send Email
    msg = Message(
        subject="Password Reset OTP",
        recipients=[user.email]
    )
    msg.body = f"Hello {user.name},\n\nYour password reset OTP is: {otp_code}\n\nThis OTP is valid for 10 minutes."
    
    # Dispatch email asynchronously in a background thread to prevent blocking HTTP workers
    Thread(target=send_async_email, args=(current_app._get_current_object(), msg)).start()

    log_action(
        user_id=user.user_id,
        action='FORGOT_PASSWORD_REQUEST',
        detail="Forgot password request initiated. OTP code sent.",
        ip=ip
    )

    return jsonify(FORGOT_PASSWORD_RESPONSE), 200


@auth_bp.route('/api/v1/auth/reset-password', methods=['POST'])
@limiter.limit("5 per minute; 20 per hour")
def api_reset_password():
    """
    POST /api/v1/auth/reset-password
    Resets password using OTP.
    """
    data = request.get_json() or {}
    email = data.get('email', '').strip()
    otp_code = data.get('otp', '').strip()
    new_password = data.get('password', '')

    if not email or not otp_code or not new_password:
        return jsonify({'msg': 'Email, OTP, and new password are required'}), 400

    if not is_strong_password(new_password):
        return jsonify({'msg': 'Password must be at least 8 characters long and contain both letters and numbers'}), 400

    user = User.query.filter_by(email=email, is_active=True).first()
    if not user:
        return jsonify({'msg': 'Invalid email or OTP'}), 400

    # Query active OTP token (the most recent one that is unused and not expired)
    otp_record = OTPToken.query.filter_by(
        user_id=user.user_id,
        used=False
    ).filter(OTPToken.expires_at > datetime.utcnow()).order_by(OTPToken.expires_at.desc()).first()

    if not otp_record:
        return jsonify({'msg': 'Invalid or expired OTP'}), 400

    # Check brute force limit
    if otp_record.failed_attempts >= 5:
        otp_record.used = True
        from app.utils.db import transaction
        with transaction():
            pass
        return jsonify({'msg': 'Too many failed attempts. This OTP has been invalidated.'}), 429

    # Validate code with constant-time comparison to prevent timing attacks
    if not secrets.compare_digest(otp_record.otp_code, otp_code):
        otp_record.failed_attempts += 1
        if otp_record.failed_attempts >= 5:
            otp_record.used = True
            from app.utils.db import transaction
            with transaction():
                pass
            return jsonify({'msg': 'Too many failed attempts. This OTP has been invalidated.'}), 429
        from app.utils.db import transaction
        with transaction():
            pass
        return jsonify({'msg': 'Invalid or expired OTP'}), 400

    # Update Password
    user.set_password(new_password)
    otp_record.used = True
    from app.utils.db import transaction
    with transaction():
        pass

    log_action(
        user_id=user.user_id,
        action='RESET_PASSWORD_SUCCESS',
        detail="Password reset successfully completed."
    )

    return jsonify({'msg': 'Password reset successful. You can now log in.'})

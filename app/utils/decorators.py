from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request
from app.services.auth_service import AuthService
from app.exceptions import AppError

def role_required(*roles):
    """
    Decorator to restrict access to endpoints based on user roles.
    Checks the JWT in cookies/headers and verifies the 'role' claim
    by resolving the user through AuthService to ensure validity.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                # verify_jwt_in_request automatically checks cookies (as configured)
                verify_jwt_in_request()
                AuthService.require_role(*roles)
            except AppError as e:
                # AuthService will throw AppError (AuthenticationError or AuthorizationError)
                return jsonify({'msg': e.message}), e.http_status
            except Exception:
                return jsonify({'msg': 'Missing or invalid session'}), 401

            return fn(*args, **kwargs)
        return wrapper
    return decorator

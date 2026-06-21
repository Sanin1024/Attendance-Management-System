from __future__ import annotations

from flask import g
from flask_jwt_extended import get_jwt_identity, get_jwt

from app.utils.db import transaction
from app.exceptions import AuthenticationError, AuthorizationError
from app.models.user import User

class AuthService:
    @staticmethod
    def get_current_user() -> User | None:
        """Request-scoped cached lookup of the logged-in user based on JWT."""
        identity = get_jwt_identity()
        if not identity:
            return None

        if "current_user" in g:
            return g.current_user

        user_id = int(identity)
        with transaction():
            user = User.query.get(user_id)

        if user is None or not user.is_active:
            # User deleted or deactivated
            g.current_user = None
            return None

        # Check session version from JWT claims against DB
        claims = get_jwt()
        jwt_session_version = claims.get('session_version')
        if jwt_session_version is not None and user.session_version != jwt_session_version:
            # Token is stale because user changed password or forced logout
            g.current_user = None
            return None

        g.current_user = user
        return user

    @staticmethod
    def require_authenticated_user() -> User:
        user = AuthService.get_current_user()
        if user is None:
            raise AuthenticationError("Authentication required or session expired")
        return user

    @staticmethod
    def require_role(*allowed_roles: str) -> User:
        """Authorization check against the DB row's role."""
        user = AuthService.require_authenticated_user()
        if user.role not in allowed_roles:
            raise AuthorizationError("You do not have permission to access this resource", user_id=user.user_id)
        return user

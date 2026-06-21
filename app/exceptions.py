class AppError(Exception):
    """Base class for all application-specific exceptions."""
    def __init__(self, message: str, http_status: int = 500, **context):
        super().__init__(message)
        self.message = message
        self.http_status = http_status
        self.context = context


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication required", **context):
        super().__init__(message, http_status=401, **context)


class AuthorizationError(AppError):
    def __init__(self, message: str = "Permission denied", **context):
        super().__init__(message, http_status=403, **context)


class UserNotFoundError(AppError):
    def __init__(self, message: str = "User not found", **context):
        super().__init__(message, http_status=404, **context)


class DatabaseError(AppError):
    """Base class for database exceptions."""
    pass


class DatabaseConfigError(DatabaseError):
    def __init__(self, message: str, **context):
        super().__init__(message, http_status=500, **context)


class DatabaseConnectionError(DatabaseError):
    def __init__(self, message: str, **context):
        super().__init__(message, http_status=503, **context)


class TransientDatabaseError(DatabaseError):
    def __init__(self, message: str, **context):
        super().__init__(message, http_status=503, **context)

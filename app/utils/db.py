from __future__ import annotations

import functools
import time
from contextlib import contextmanager
from typing import Callable, Iterator, TypeVar

from flask import current_app
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.extensions import db
from app.exceptions import (
    DatabaseConfigError,
    DatabaseConnectionError,
    TransientDatabaseError,
)

T = TypeVar("T")

_TRANSIENT_MYSQL_CODES = {1205, 1213, 2003, 2006, 2013}
_FATAL_CONFIG_CODES = {1045, 1049}

def _classify_operational_error(exc: OperationalError) -> DatabaseConfigError | TransientDatabaseError | DatabaseConnectionError:
    code = exc.orig.args[0] if exc.orig and exc.orig.args else None
    if code in _FATAL_CONFIG_CODES:
        return DatabaseConfigError(f"Database configuration error (code {code})", mysql_code=code)
    if code in _TRANSIENT_MYSQL_CODES:
        return TransientDatabaseError(f"Transient database error (code {code})", mysql_code=code)
    return DatabaseConnectionError(f"Database connection failed (code {code})", mysql_code=code)


@contextmanager
def transaction() -> Iterator[Session]:
    """Yield the request-scoped session inside a commit/rollback boundary."""
    session = db.session
    try:
        yield session
        session.commit()
    except OperationalError as exc:
        session.rollback()
        classified = _classify_operational_error(exc)
        if current_app:
            current_app.logger.error(f"DB Operational Error: {exc}", exc_info=exc)
        raise classified from exc
    except IntegrityError as exc:
        session.rollback()
        if current_app:
            current_app.logger.warning(f"DB Integrity Error: {exc}", exc_info=exc)
        raise
    except Exception:
        session.rollback()
        raise


def with_retry(
    operation: str,
    max_attempts: int = 3,
    base_delay_seconds: float = 0.2,
) -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 0
            while True:
                attempt += 1
                try:
                    return func(*args, **kwargs)
                except TransientDatabaseError:
                    if attempt >= max_attempts:
                        if current_app:
                            current_app.logger.error(f"Retry exhausted for {operation} after {attempt} attempts")
                        raise
                    delay = base_delay_seconds * (2 ** (attempt - 1))
                    if current_app:
                        current_app.logger.warning(f"Retrying {operation} (attempt {attempt}). Delay: {delay}s")
                    time.sleep(delay)
        return wrapper
    return decorator

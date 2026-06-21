from flask import request
from app.extensions import db
from app.models.audit_log import AuditLog

def log_action(user_id, action, table_name=None, record_id=None, old_value=None, new_value=None, detail=None, ip=None):
    """
    Utility function to log an action to the audit_log table.
    """
    if ip is None:
        try:
            # Check if request context exists
            if request:
                ip = request.headers.get('X-Forwarded-For', request.remote_addr)
                if ip and ',' in ip:
                    ip = ip.split(',')[0].strip()
        except Exception:
            ip = None

    log = AuditLog(
        user_id=user_id,
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_value=old_value,
        new_value=new_value,
        detail=detail,
        ip_address=ip
    )
    
    db.session.add(log)
    try:
        from app.utils.db import transaction
        with transaction():
            pass
    except Exception:
        db.session.rollback()
        # In case we were inside another transaction, try to add it without committing
        # and let the parent transaction commit it.
        try:
            db.session.add(log)
        except Exception:
            pass

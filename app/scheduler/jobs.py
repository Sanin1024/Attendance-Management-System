def daily_attendance_alert_job():
    """
    APScheduler job function that runs inside the Flask app context
    to check low attendance and send alert emails.
    """
    import app.extensions as ext
    app = ext.flask_app_ref
    if not app:
        print("daily_attendance_alert_job failed: Flask app instance not found.")
        return
    with app.app_context():
        from app.services.alert_service import send_low_attendance_alerts
        print("Executing daily attendance alerts job...")
        alerts_count = send_low_attendance_alerts()
        print(f"Daily attendance alerts job finished. Sent {alerts_count} alerts.")

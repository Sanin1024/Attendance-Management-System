from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from app.extensions import bg_scheduler


def start_scheduler(flask_app):
    """
    Start APScheduler for the dedicated scheduler process.
    Web workers should not call this; otherwise each worker can create its own
    in-process scheduler instance.
    """
    if bg_scheduler.running:
        return

    jobstores = {
        'default': SQLAlchemyJobStore(url=flask_app.config['SQLALCHEMY_DATABASE_URI'])
    }
    bg_scheduler.configure(
        jobstores=jobstores,
        coalesce=True,
        max_instances=1
    )

    from app.scheduler.jobs import daily_attendance_alert_job

    bg_scheduler.add_job(
        id='daily_attendance_alert',
        func=daily_attendance_alert_job,
        args=[],
        trigger='cron',
        hour=8,
        minute=0,
        replace_existing=True
    )

    bg_scheduler.start()

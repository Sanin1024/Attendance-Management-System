import signal
import time

from app import create_app
from app.extensions import bg_scheduler
from app.scheduler.service import start_scheduler


def main():
    flask_app = create_app()
    start_scheduler(flask_app)
    print("APScheduler process started.")

    shutdown_requested = False

    def request_shutdown(signum, frame):
        nonlocal shutdown_requested
        shutdown_requested = True

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    try:
        while not shutdown_requested:
            time.sleep(1)
    finally:
        if bg_scheduler.running:
            bg_scheduler.shutdown(wait=False)
        print("APScheduler process stopped.")


if __name__ == '__main__':
    main()

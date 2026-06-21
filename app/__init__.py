import os
from flask import Flask, redirect, url_for, request, jsonify
from flask_wtf.csrf import CSRFProtect, ValidationError, validate_csrf
from flasgger import Swagger
from app.config import Config
from app.extensions import db, jwt, mail, bcrypt, limiter, migrate

def create_app(config_class=Config):
    flask_app = Flask(__name__)
    flask_app.config.from_object(config_class)

    # Store global reference for background jobs
    import app.extensions as ext
    ext.flask_app_ref = flask_app

    # Initialize extensions
    db.init_app(flask_app)
    migrate.init_app(flask_app, db)
    jwt.init_app(flask_app)

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        from app.models.user import TokenBlocklist
        jti = jwt_payload["jti"]
        token = TokenBlocklist.query.filter_by(jti=jti).first()
        return token is not None

    mail.init_app(flask_app)
    bcrypt.init_app(flask_app)
    limiter.init_app(flask_app)


    # Initialize Flasgger (Swagger UI)
    Swagger(flask_app)

    # Register Blueprints
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.teacher import teacher_bp
    from app.routes.student import student_bp

    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(admin_bp)
    flask_app.register_blueprint(teacher_bp)
    flask_app.register_blueprint(student_bp)

    # Register Global Error Handlers
    from app.errors import register_error_handlers
    register_error_handlers(flask_app)

    # Root redirect
    @flask_app.route('/')
    def index():
        return redirect(url_for('auth.render_login'))

    # Health Check Endpoint
    @flask_app.route('/healthz', methods=['GET'])
    def health_check():
        from sqlalchemy import text
        try:
            db.session.execute(text('SELECT 1'))
            return jsonify({'status': 'healthy'}), 200
        except Exception as e:
            return jsonify({'status': 'unhealthy', 'reason': str(e)}), 503

    # Custom global CSRF protection
    @flask_app.before_request
    def csrf_protect_check():
        # Only validate state-modifying requests
        if request.method in ['POST', 'PUT', 'DELETE']:
            # List of excluded endpoints that don't require CSRF checks (e.g. login itself, auth requests)
            excluded_paths = [
                '/api/v1/auth/login',
                '/api/v1/auth/logout',
                '/api/v1/auth/refresh',
                '/api/v1/auth/forgot-password',
                '/api/v1/auth/reset-password'
            ]
            if request.path in excluded_paths:
                return

            csrf_token = request.headers.get('X-CSRF-Token')
            if not csrf_token:
                return jsonify({'msg': 'Missing CSRF Token'}), 403
            try:
                # Decodes and checks if token corresponds to session's CSRF secret
                validate_csrf(csrf_token)
            except ValidationError:
                return jsonify({'msg': 'Invalid CSRF Token'}), 403

    # Global HTTP size limit error handler
    @flask_app.errorhandler(413)
    def request_entity_too_large(error):
        return jsonify({'msg': 'File too large'}), 413

    # APScheduler is disabled in web workers by default. Run
    # `python -m app.scheduler.runner` as a separate process for scheduled jobs.
    if flask_app.config.get('ENABLE_SCHEDULER') and not flask_app.testing and not os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        try:
            from app.scheduler.service import start_scheduler
            start_scheduler(flask_app)
        except Exception as e:
            # Print warning but allow app startup (e.g. during migrations or when database is not yet ready)
            print(f"APScheduler initialization warning: {str(e)}")

    # Create tables inside context if they don't exist (only in testing mode)
    if flask_app.testing:
        with flask_app.app_context():
            # Ensure database tables exist
            # We import models here to ensure registration
            import app.models
            try:
                db.create_all()
            except Exception as e:
                print(f"Database table generation warning during testing: {str(e)}")

    return flask_app

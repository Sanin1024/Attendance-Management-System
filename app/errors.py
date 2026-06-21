import logging
from flask import jsonify
from app.exceptions import AppError

def register_error_handlers(app):
    @app.errorhandler(AppError)
    def handle_app_error(error):
        app.logger.warning(
            f"AppError: {error.message}",
            extra={"error_type": type(error).__name__, "context": error.context}
        )
        return jsonify({
            "error": type(error).__name__,
            "message": error.message
        }), error.http_status

    @app.errorhandler(500)
    def handle_internal_server_error(error):
        app.logger.error("Unhandled Exception", exc_info=error)
        return jsonify({
            "error": "InternalServerError",
            "message": "An unexpected error occurred"
        }), 500

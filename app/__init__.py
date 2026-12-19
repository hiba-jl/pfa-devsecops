"""MiniTickets : application de démonstration du PFA DevSecOps (version corrigée)."""

import os

from flask import Flask

from . import db, routes


def create_app() -> Flask:
    app = Flask(__name__)
    # Aucun secret par défaut : l'application refuse de démarrer sans configuration.
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    app.config["DATABASE_URL"] = os.environ["DATABASE_URL"]
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    db.init_app(app)
    app.register_blueprint(routes.bp)

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    return app

"""MiniTickets : application de démonstration du PFA DevSecOps.

ATTENTION : cette version contient des failles VOLONTAIRES.
Ne jamais l'exposer sur Internet (voir docs/vulnerabilites-volontaires.md).
"""

import os

from flask import Flask

from . import db, routes


def create_app() -> Flask:
    app = Flask(__name__)
    # Aucun secret par défaut : l'application refuse de démarrer sans configuration.
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    app.config["DATABASE_URL"] = os.environ["DATABASE_URL"]
    db.init_app(app)
    app.register_blueprint(routes.bp)
    return app

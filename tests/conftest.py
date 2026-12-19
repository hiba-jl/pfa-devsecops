import os

import pytest

os.environ.setdefault("SECRET_KEY", os.urandom(16).hex())

from app import create_app  # noqa: E402
from app.db import SCHEMA, get_db  # noqa: E402


@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    with app.app_context():
        get_db().execute(SCHEMA)
        get_db().execute("TRUNCATE users, tickets RESTART IDENTITY CASCADE")
    return app


@pytest.fixture
def login(app):
    """Crée un utilisateur et renvoie son client HTTP connecté."""

    def _login(name):
        client = app.test_client()
        creds = {"username": name, "password": "motdepasse-" + name}
        assert client.post("/register", data=creds).status_code == 302
        assert client.post("/login", data=creds).status_code == 302
        return client

    return _login

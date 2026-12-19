"""Tests de non-régression : chaque faille corrigée a son test."""

from app.routes import hash_password


def test_v1_sql_injection(login):
    login("alice").post("/api/tickets", json={"title": "secret d'alice"})
    bob = login("bob")
    assert bob.get("/api/tickets", query_string={"q": "' OR 1=1 --"}).json == []


def test_v2_stored_xss(login):
    c = login("alice")
    c.post("/", data={"title": "t", "body": "<script>alert(1)</script>"})
    assert "<script>alert(1)</script>" not in c.get("/").text


def test_v3_password_hash_is_salted():
    assert hash_password("motdepasse") != hash_password("motdepasse")


def test_v4_idor(login):
    ticket = login("alice").post("/api/tickets", json={"title": "privé"}).json["id"]
    assert login("bob").get(f"/api/tickets/{ticket}").status_code == 404


def test_v5_security_headers(app):
    headers = app.test_client().get("/login").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"

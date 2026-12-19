"""Tests fonctionnels : ils passent avant ET après les corrections de sécurité."""


def test_health(app):
    assert app.test_client().get("/health").json == {"status": "ok"}


def test_auth_required(app):
    client = app.test_client()
    assert client.get("/").status_code == 302
    assert client.get("/api/tickets").status_code == 401


def test_bad_login(app, login):
    login("alice")
    r = app.test_client().post("/login", data={"username": "alice", "password": "faux"})
    assert r.status_code == 401


def test_duplicate_and_short_password(app, login):
    login("alice")
    c = app.test_client()
    assert c.post("/register", data={"username": "alice", "password": "x" * 10}).status_code == 400
    assert c.post("/register", data={"username": "bob", "password": "court"}).status_code == 400


def test_create_list_get(login):
    c = login("alice")
    r = c.post("/api/tickets", json={"title": "Imprimante", "body": "en panne"})
    assert r.status_code == 201
    assert c.get(f"/api/tickets/{r.json['id']}").json["title"] == "Imprimante"
    assert len(c.get("/api/tickets").json) == 1
    assert c.get("/api/tickets/999").status_code == 404


def test_search(login):
    c = login("alice")
    for t in ("VPN lent", "Écran noir"):
        c.post("/api/tickets", json={"title": t})
    assert [t["title"] for t in c.get("/api/tickets?q=vpn").json] == ["VPN lent"]


def test_web_page_and_logout(login):
    c = login("alice")
    c.post("/", data={"title": "Depuis le web", "body": "bonjour"})
    assert "Depuis le web" in c.get("/").text
    c.post("/logout")
    assert c.get("/").status_code == 302


def test_invalid_payload(login):
    c = login("alice")
    assert c.post("/api/tickets", json={"title": " "}).status_code == 400
    assert c.post("/api/tickets", json=["x"]).status_code == 400

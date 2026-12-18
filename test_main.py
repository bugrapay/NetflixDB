import pytest

import main

USER = {"name": "Ada", "surname": "Test", "username": "ada",
        "email": "ada@example.com", "password": "first-pass", "location": "Izmir"}


@pytest.fixture
def app():
    return main.create_app({
        "TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-key-that-is-at-least-32-bytes",
        "SMTP_USER": "sender@example.com", "SMTP_PASSWORD": "unused"})


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, **changes):
    return client.post("/users", json={**USER, **changes})


def login(client, username="ada", password="first-pass"):
    r = client.post("/login", json={"username": username, "password": password})
    return r, {"Authorization": f"Bearer {(r.json or {}).get('access_token')}"}


def test_register_and_login(client, app):
    r = register(client)
    assert r.status_code == 201
    assert "password" not in r.text and "email" not in r.json
    with app.app_context():
        assert main.User.query.one().password_hash != USER["password"]
    assert login(client)[0].status_code == 200
    assert login(client, password="wrong")[0].status_code == 401
    assert login(client, username="nobody")[0].status_code == 401


def test_bad_input(client):
    assert client.post("/users", json={"name": "x"}).status_code == 400
    assert client.post("/login", data="x").status_code == 400
    register(client)
    assert register(client).status_code == 409


def test_users_need_token_and_only_own_account_changes(client):
    register(client)
    register(client, username="bob", email="bob@example.com")
    assert client.get("/users").status_code == 401
    _, auth = login(client)
    assert len(client.get("/users", headers=auth).json) == 2
    assert client.get("/users/1", headers=auth).json["username"] == "ada"
    assert client.patch("/users/2", headers=auth, json={"name": "X"}).status_code == 403
    assert client.delete("/users/2", headers=auth).status_code == 403
    r = client.patch("/users/1", headers=auth, json={"name": "Eda", "password": "second"})
    assert r.json["name"] == "Eda"
    assert login(client, password="second")[0].status_code == 200
    assert client.patch("/users/1", headers=auth, json={"name": ""}).status_code == 400
    assert client.delete("/users/1", headers=auth).status_code == 204


def test_password_reset_token_works_once(client, monkeypatch):
    sent = []
    monkeypatch.setattr(main, "send_reset_email", lambda to, token: sent.append(token))
    register(client)
    assert client.post("/password/forgot", json={"email": "no@example.com"}).status_code == 200
    assert sent == []
    client.post("/password/forgot", json={"email": USER["email"]})
    body = {"token": sent[0], "password": "new-pass"}
    assert client.post("/password/reset", json=body).status_code == 200
    assert login(client, password="new-pass")[0].status_code == 200
    assert client.post("/password/reset", json=body).status_code == 400


def test_films(client):
    assert len(client.get("/films").json) == 8
    assert client.post("/films", json={"name": "Dune"}).status_code == 401
    register(client)
    _, auth = login(client)
    r = client.post("/films", headers=auth, json={"name": "Dune", "year": 2021})
    assert r.status_code == 201
    assert len(client.get("/films").json) == 9

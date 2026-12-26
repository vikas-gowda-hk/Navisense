import logging

import pytest
from app.models import User
from app.repositories import users

from tests.conftest import PASSWORD


def test_register_login_logout(client, new_user):
    headers, user = new_user("Kavya")
    assert client.get("/api/users/me", headers=headers).json()["name"] == "Kavya"
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/users/me", headers=headers).json()["code"] == "invalid_token"  # the old token is dead
    assert client.post("/api/auth/login", json={"email": user["email"].upper(), "password": PASSWORD}).status_code == 200


def test_password_is_hashed(db, new_user):
    _, user = new_user()
    stored = db.get(User, user["id"]).password_hash
    assert stored.startswith("$argon2") and PASSWORD not in stored


@pytest.mark.parametrize("body, field", [
    ({"name": "A", "email": "a@example.com", "password": PASSWORD}, "name"),
    ({"name": "Asha", "email": "not-an-email", "password": PASSWORD}, "email"),
    ({"name": "Asha", "email": "a@example.com", "password": "short1"}, "password"),
    ({"name": "Asha", "email": "a@example.com", "password": "onlyletters"}, "password"),
])
def test_register_validation(client, body, field):
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 422 and r.json()["fields"][0]["field"] == field


def test_nobody_can_register_as_administrator(client):
    body = {"name": "Mallory", "email": "m@example.com", "password": PASSWORD, "role": "administrator"}
    assert client.post("/api/auth/register", json=body).status_code == 422


def test_wrong_password_and_duplicate_email(client, new_user):
    _, user = new_user()
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "Wrong1234"}).status_code == 401
    again = client.post("/api/auth/register", json={"name": "Copy", "email": user["email"], "password": PASSWORD})
    assert again.json()["code"] == "email_taken"


def test_login_rate_limit(client):
    codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "Wrong1234"}).status_code for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429


def test_password_reset(client, new_user, caplog):
    _, user = new_user()
    with caplog.at_level(logging.WARNING):
        client.post("/api/auth/forgot-password", json={"email": user["email"]})
    token = caplog.text.split("token=")[1].split()[0]
    body = {"token": token, "password": "Changed456"}
    assert client.post("/api/auth/reset-password", json=body).status_code == 204
    assert client.post("/api/auth/reset-password", json=body).json()["code"] == "bad_reset_link"  # works only once
    assert client.post("/api/auth/login", json={"email": user["email"], "password": "Changed456"}).status_code == 200


def test_forgot_password_does_not_reveal_accounts(client, new_user):
    _, user = new_user()
    known = client.post("/api/auth/forgot-password", json={"email": user["email"]})
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())


@pytest.mark.parametrize("role, expected", [("traveller", 403), ("contributor", 403), ("reporter", 403), ("fleet", 403), ("admin", 200)])
@pytest.mark.parametrize("path", ["/api/admin/overview", "/api/admin/users", "/api/simulation"])
def test_admin_pages_need_admin(client, login, role, expected, path):
    assert client.get(path, headers=login(role)).status_code == expected


def test_no_login_no_access(client):
    for path in ("/api/users/me", "/api/admin/overview", "/api/notifications", "/api/fleet/overview", "/api/emergency/events"):
        assert client.get(path).status_code == 401


def test_only_fleet_operator_sees_fleet(client, login):
    assert client.get("/api/fleet/overview", headers=login("fleet")).json()["company"] == "Sahyadri Demo Travels"
    assert client.get("/api/fleet/overview", headers=login("traveller")).status_code == 403


def test_admin_changes_role_and_it_works_at_once(client, new_user, db):
    boss_headers, boss = new_user("Boss")
    member_headers, member = new_user("Member")
    row = db.get(User, boss["id"])
    row.role = users.role(db, "administrator")
    db.commit()
    r = client.put(f"/api/admin/users/{member['id']}/role", headers=boss_headers, json={"role": "fleet_operator", "company": "Kaveri Tours"})
    assert r.status_code == 204
    assert client.get("/api/fleet/overview", headers=member_headers).json()["company"] == "Kaveri Tours"
    row.role = users.role(db, "traveller")
    db.commit()


def test_demo_admin_cannot_change_accounts(client, login, new_user):
    _, user = new_user()
    r = client.put(f"/api/admin/users/{user['id']}/active", headers=login("admin"), json={"is_active": False})
    assert r.json()["code"] == "demo_account"


def test_users_cannot_touch_each_others_data(client, new_user):
    a, _ = new_user()
    b, _ = new_user()
    vehicle = client.post("/api/vehicles", headers=a, json={"label": "Bike", "category": "motorcycle"}).json()
    contact = client.post("/api/emergency/contacts", headers=a, json={"name": "Amma", "phone": "+91 9000000000"}).json()
    assert client.delete(f"/api/vehicles/{vehicle['id']}", headers=b).status_code == 404
    assert client.delete(f"/api/emergency/contacts/{contact['id']}", headers=b).status_code == 404


def test_delete_account_removes_personal_data(client, new_user, db):
    headers, user = new_user()
    client.post("/api/vehicles", headers=headers, json={"label": "Bike", "category": "motorcycle"})
    assert client.delete("/api/users/me", headers=headers).status_code == 204
    assert db.get(User, user["id"]) is None

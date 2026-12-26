"""Demo logins are public, so the demo administrator must never see or change real people's data."""
from app.api import deps


def test_demo_admin_cannot_see_real_people(client, new_user, login):
    headers, me = new_user("Real Person")
    client.post("/api/emergency/sos", headers=headers, json={"lat": 13.1, "lon": 75.5})
    client.post("/api/wildlife", headers=headers, json={"species": "tiger", "lat": 11.73989, "lon": 76.6611, "note": "secret den"})
    client.post("/api/reports", headers=headers, data={"category": "accident", "description": "Two cars", "lat": 12.52, "lon": 76.89})
    admin = login("admin")
    pages = ["users?q=", "emergencies", "audit", "reports", "wildlife", "reviews", "overview"]
    seen = "".join(client.get(f"/api/admin/{page}", headers=admin).text for page in pages)
    for private in ("Real Person", me["email"], "13.1,", "11.73989", "secret den"):
        assert private not in seen


def test_demo_admin_cannot_close_a_real_emergency(client, new_user, login):
    headers, _ = new_user()
    event = client.post("/api/emergency/sos", headers=headers, json={}).json()
    r = client.post(f"/api/emergency/events/{event['id']}/close", headers=login("admin"), json={"status": "resolved"})
    assert r.status_code == 404


def test_settings_are_read_only_on_a_public_demo_site(client, login, monkeypatch):
    admin = login("admin")
    config = client.get("/api/routes/risk-config").json()
    monkeypatch.setattr(deps, "get_settings", lambda: type("S", (), {"is_production": True}))
    assert client.put("/api/admin/risk-config", headers=admin, json=config).json()["code"] == "demo_account"
    assert client.patch("/api/admin/rules/1", headers=admin, json={"is_active": False}).status_code == 403

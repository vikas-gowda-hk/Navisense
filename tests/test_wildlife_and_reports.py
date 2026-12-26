import io
from datetime import timedelta

import pytest
from app.core.clock import utcnow
from app.models import WildlifeReport, WildlifeSpecies
from app.models.common import lat_lon
from app.services import wildlife
from PIL import Image


@pytest.fixture
def spot(network):
    return network.roads["gpt-bandipur"].line.at(9000)


def send(client, headers, spot, species="elephant", **extra):
    return client.post("/api/wildlife", headers=headers, json={"species": species, "lat": spot[0], "lon": spot[1], **extra})


@pytest.mark.parametrize("role, status", [("traveller", "unverified"), ("reporter", "under_review"), ("admin", "verified")])
def test_status_depends_on_who_reports(client, login, spot, role, status):
    assert send(client, login(role), spot).json()["status"] == status


def test_public_never_sees_the_exact_spot(client, login, real_admin, spot):
    send(client, login("traveller"), spot, "tiger", note="near the big rock")
    public = client.get("/api/wildlife").json()[0]
    assert "lat" not in public and "note" not in public
    assert public["animal"]["en"] == "large wild animal" and public["species"] == "sensitive"
    assert len(public["stretch"]) >= 2
    admin = client.get("/api/admin/wildlife", headers=real_admin).json()[0]
    assert admin["species"] == "tiger" and admin["lat"] == pytest.approx(spot[0])
    # The home screen must not leak it either.
    alert = client.get("/api/dashboard", params={"lat": spot[0], "lon": spot[1]}).json()["alerts"][0]
    assert "tiger" not in str(alert).lower().replace("tiger reserve", "") and alert["point"][0] != round(spot[0], 5)


def test_two_people_reporting_the_same_animal_raise_confidence(client, new_user, spot):
    first = send(client, new_user()[0], spot).json()
    second = send(client, new_user()[0], (spot[0] + 0.003, spot[1])).json()
    assert second["confidence"] > first["confidence"]


def test_one_person_cannot_raise_their_own_confidence(client, new_user, spot):
    headers, _ = new_user()
    assert send(client, headers, spot).json()["confidence"] == send(client, headers, spot).json()["confidence"]


def test_expiry_depends_on_animal_and_status(db):
    elephant = db.query(WildlifeSpecies).filter_by(code="elephant").one()
    deer = db.query(WildlifeSpecies).filter_by(code="deer").one()
    now = utcnow()
    assert wildlife.expiry(elephant, "verified", now) - now == timedelta(minutes=180)
    assert wildlife.expiry(elephant, "unverified", now) - now == timedelta(minutes=90)
    assert wildlife.expiry(deer, "verified", now) < wildlife.expiry(elephant, "verified", now)


def test_old_reports_disappear_and_are_marked_expired(client, login, spot, db):
    report_id = send(client, login("admin"), spot).json()["id"]
    row = db.get(WildlifeReport, report_id)
    row.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert client.get("/api/wildlife").json() == []  # hidden even before the clean-up job runs
    assert wildlife.expire_old(db) == 1
    db.refresh(row)
    assert row.status == "expired"


def test_admin_review_and_history(client, login, spot):
    admin = login("admin")
    a, b = (send(client, login("traveller"), spot, s).json()["id"] for s in ("elephant", "deer"))
    assert client.post(f"/api/admin/wildlife/{a}/review", headers=admin, json={"status": "verified"}).json()["status"] == "verified"
    client.post(f"/api/admin/wildlife/{b}/review", headers=admin, json={"status": "rejected", "note": "Wrong place"})
    assert [w["status"] for w in client.get("/api/wildlife").json()] == ["verified"]
    assert {(r["from"], r["to"]) for r in client.get("/api/admin/reviews", headers=admin).json()[:2]} == {
        ("unverified", "verified"), ("unverified", "rejected")}


def test_sighting_time_must_be_recent(client, login, spot):
    old = (utcnow() - timedelta(hours=8)).isoformat()
    assert send(client, login("traveller"), spot, seen_at=old).json()["code"] == "bad_time"


def test_only_travellers_on_that_road_are_told(client, new_user, login, spot):
    on_route, _ = new_user()
    elsewhere, _ = new_user()
    soon = (utcnow() + timedelta(hours=1)).isoformat()
    base = {"vehicle": "car", "depart_at": soon, "preference": "fastest"}
    assert client.post("/api/trips", headers=on_route, json={"origin": "mysuru", "destination": "ooty", **base}).status_code == 201
    assert client.post("/api/trips", headers=elsewhere, json={"origin": "hassan", "destination": "belur", **base}).status_code == 201
    send(client, login("admin"), spot)
    mine = client.get("/api/notifications", headers=on_route).json()
    assert mine["unread"] == 1 and mine["items"][0]["category"] == "wildlife"
    assert "Do not stop to look" in mine["items"][0]["body"]["en"] and mine["items"][0]["body"]["kn"]
    assert client.get("/api/notifications", headers=elsewhere).json()["unread"] == 0


# ---- road reports -----------------------------------------------------------------------------------------

def photo(size=(2400, 1200)) -> bytes:
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    Image.new("RGB", size, "green").save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


def road_report(client, headers, lat=12.5218, lon=76.8951, category="breakdown", image=None):
    files = {"image": ("photo.jpg", image, "image/jpeg")} if image else None
    return client.post("/api/reports", headers=headers, files=files,
                       data={"category": category, "description": "Lorry stopped in the left lane", "lat": lat, "lon": lon})


def test_report_needs_approval(client, new_user, login):
    report = road_report(client, new_user()[0]).json()
    assert report["status"] == "pending" and client.get("/api/reports").json() == []
    client.post(f"/api/admin/reports/{report['id']}/review", headers=login("admin"), json={"status": "approved", "expires_in_hours": 2})
    assert [r["id"] for r in client.get("/api/reports").json()] == [report["id"]]
    client.post(f"/api/admin/reports/{report['id']}/review", headers=login("admin"), json={"status": "resolved"})
    assert client.get("/api/reports").json() == []


def test_duplicate_reports_are_linked(client, new_user):
    first = road_report(client, new_user()[0]).json()
    near = road_report(client, new_user()[0], lat=12.5230).json()
    far = road_report(client, new_user()[0], lat=12.60).json()
    other_kind = road_report(client, new_user()[0], category="accident").json()
    assert near["duplicate_of"] == first["id"]
    assert far["duplicate_of"] is None and other_kind["duplicate_of"] is None


def test_photo_is_resized_and_stripped(client, new_user):
    url = road_report(client, new_user()[0], image=photo()).json()["image"]
    image = client.get(url)
    assert image.status_code == 200 and b"SecretCamera" not in image.content
    assert max(Image.open(io.BytesIO(image.content)).size) <= 1600


@pytest.mark.parametrize("data", [b"<script>alert(1)</script>", b"MZ" + b"0" * 500])
def test_fake_images_are_refused(client, new_user, data):
    assert road_report(client, new_user()[0], image=data).json()["code"] == "bad_image"


def test_image_path_cannot_escape(client):
    for name in ("..%2F..%2F.env", "x.jpg", "a" * 32 + ".png"):
        assert client.get(f"/api/reports/images/{name}").status_code == 404


def test_location_is_stored_in_postgis(client, new_user, db):
    from app.models import CommunityReport
    report = road_report(client, new_user()[0]).json()
    assert lat_lon(db.get(CommunityReport, report["id"]).geom) == pytest.approx((12.5218, 76.8951))

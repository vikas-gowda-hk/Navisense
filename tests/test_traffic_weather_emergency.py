from datetime import datetime, timedelta

import httpx
import pytest
from app.core.clock import IST, utcnow
from app.models import WeatherRecord
from app.services import mailer
from app.services.weather import WeatherService, record_history, sample_weather, weather_service

from ml.generate_data import generate
from ml.predict import predict_recovery
from ml.queue_model import baseline_minutes, recovery_minutes

JAM = {"incident": "accident", "severity": 2, "lanes_total": 3, "lanes_blocked": 2, "queue_m": 1200, "inflow_vph": 2400,
       "outflow_vph": 1300, "speed_kmh": 14, "hour": 9, "is_weekend": 0, "rain_mm": 0}


# ---- traffic ------------------------------------------------------------------------------------------------

def test_forecast_is_a_range_and_says_it_is_synthetic():
    f = predict_recovery(JAM)
    assert 5 <= f["low_min"] < f["high_min"] <= 400
    assert f["method"] == "ml_synthetic"


def test_longer_queue_takes_longer():
    short, long = (predict_recovery(JAM | {"queue_m": q})["likely_min"] for q in (100, 5000))
    assert long > short
    assert baseline_minutes(JAM | {"queue_m": 5000}) > baseline_minutes(JAM | {"queue_m": 100})


def test_queue_cannot_end_before_the_incident_is_cleared():
    assert recovery_minutes(JAM, clear_minutes=40) > 40


def test_synthetic_data_is_sane():
    data = generate(300, seed=1)
    assert len(data) == 300 and data.recovery_min.between(1, 360).all() and (data.lanes_blocked <= data.lanes_total).all()


def test_model_beats_the_simple_formula(client):
    info = client.post("/api/traffic/forecast", json={}).json()["model"]
    errors = info["mean_absolute_error_min"]
    assert info["data"] == "synthetic" and errors["gradient_boosting_median"] < errors["queue_formula"]


def test_forecast_validation(client):
    assert client.post("/api/traffic/forecast", json={"lanes_total": 1, "lanes_blocked": 3}).status_code == 422


def test_incident_slows_the_route(client, login):
    def quickest():
        body = {"origin": "nanjangud", "destination": "gundlupet", "depart_at": utcnow().isoformat()}
        return client.post("/api/routes/search", json=body).json()["options"][0]
    before = quickest()
    r = client.post("/api/admin/incidents", headers=login("admin"),
                    json={"kind": "accident", "road": "njd-gpt", "km": 10, "severity": 3, "queue_m": 2000})
    after = quickest()
    assert after["minutes"] > before["minutes"] and after["risk"] > before["risk"]
    assert "not a promise" in str(after["alerts"])
    client.post(f"/api/admin/incidents/{r.json()['id']}/clear", headers=login("admin"))
    assert abs(quickest()["minutes"] - before["minutes"]) <= 1


# ---- weather --------------------------------------------------------------------------------------------------

def test_sample_weather_is_labelled_and_repeatable():
    when = datetime(2026, 7, 15, 10, tzinfo=IST)
    a, b = sample_weather(13.1, 75.5, when, ghat=True), sample_weather(13.1, 75.5, when, ghat=True)
    assert a == b and a.source == "sample" and a.rain_mm > 0  # monsoon in the Western Ghats
    assert sample_weather(13.1, 75.5, datetime(2026, 2, 15, 12, tzinfo=IST)).rain_mm == 0


def test_live_weather_is_parsed(monkeypatch):
    hour = utcnow().replace(minute=0, second=0, microsecond=0)
    hourly = {"time": [hour.strftime("%Y-%m-%dT%H:00")], "temperature_2m": [19.5], "precipitation": [8.2],
              "wind_speed_10m": [22.0], "visibility": [900.0], "weather_code": [65]}
    monkeypatch.setattr("app.services.weather.get_settings", lambda: type("S", (), {"weather_provider": "open-meteo", "weather_api_url": "https://weather.test"}))
    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Response(200, json={"hourly": hourly}, request=httpx.Request("GET", url)))
    service = WeatherService()
    service.prefetch([(13.1, 75.5)])
    w = service.at(13.1, 75.5, hour)
    assert (w.source, w.rain_mm, w.visibility_m) == ("open-meteo", 8.2, 900.0)


def test_weather_outage_falls_back_to_sample(monkeypatch):
    calls = []

    def broken(url, **kw):
        calls.append(1)
        raise httpx.ConnectError("no internet")
    monkeypatch.setattr("app.services.weather.get_settings", lambda: type("S", (), {"weather_provider": "open-meteo", "weather_api_url": "https://weather.test"}))
    monkeypatch.setattr(httpx, "get", broken)
    service = WeatherService()
    service.prefetch([(13.1, 75.5)])
    service.prefetch([(12.0, 76.5)])
    assert service.at(13.1, 75.5, utcnow()).source == "sample" and len(calls) == 1  # it waits before trying again


def test_weather_history_is_saved_once_an_hour(db):
    assert record_history(db) >= 8
    assert record_history(db) == 0
    assert {w.provider for w in db.query(WeatherRecord)} == {"sample"}


# ---- emergency -------------------------------------------------------------------------------------------------

def test_sos_without_email_setup_says_so(client, new_user):
    headers, _ = new_user()
    client.post("/api/emergency/contacts", headers=headers, json={"name": "Amma", "email": "amma@example.com"})
    client.post("/api/emergency/contacts", headers=headers, json={"name": "Anna", "phone": "+91 9000000000"})
    event = client.post("/api/emergency/sos", headers=headers, json={"lat": 13.1, "lon": 75.5, "accuracy_m": 12}).json()
    assert {d["contact"]: d["status"] for d in event["deliveries"]} == {"Amma": "not_configured", "Anna": "no_email"}
    note = client.get("/api/notifications", headers=headers).json()["items"][0]
    assert "has not contacted the police or an ambulance" in note["body"]["en"]


def test_sos_reports_real_delivery_result(client, new_user, monkeypatch):
    headers, _ = new_user("Ravi")
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: sent.append((to, body)) or "sent")
    client.post("/api/emergency/contacts", headers=headers, json={"name": "Amma", "email": "amma@example.com"})
    event = client.post("/api/emergency/sos", headers=headers, json={"lat": 13.1, "lon": 75.5, "message": "Help"}).json()
    assert event["deliveries"][0]["status"] == "sent" and "13.10000" in sent[0][1] and "112" in sent[0][1]


def test_demo_sos_never_sends(client, login, monkeypatch):
    monkeypatch.setattr(mailer, "send", lambda *a: pytest.fail("a demo must not send email"))
    event = client.post("/api/emergency/sos", headers=login("traveller"), json={}).json()
    assert event["is_demo"] and event["lat"] is None and {d["status"] for d in event["deliveries"]} == {"demo"}


def test_sos_can_be_closed_once(client, new_user):
    headers, _ = new_user()
    event_id = client.post("/api/emergency/sos", headers=headers, json={}).json()["id"]
    url = f"/api/emergency/events/{event_id}/close"
    assert client.post(url, headers=headers, json={"status": "resolved"}).json()["status"] == "resolved"
    assert client.post(url, headers=headers, json={"status": "resolved"}).status_code == 409
    assert client.post(url, headers=new_user()[0], json={"status": "resolved"}).status_code == 404


# ---- trip sharing ------------------------------------------------------------------------------------------------

def test_trip_sharing(client, new_user):
    headers, _ = new_user()
    body = {"origin": "mysuru", "destination": "madikeri", "vehicle": "car", "depart_at": (utcnow() + timedelta(hours=1)).isoformat()}
    trip = client.post("/api/trips", headers=headers, json=body).json()
    token = client.put(f"/api/trips/{trip['id']}/share", headers=headers, json={"hours": 2}).json()["token"]
    client.put(f"/api/trips/{trip['id']}/location", headers=headers, json={"lat": 12.3, "lon": 76.3})
    shared = client.get(f"/api/shared/{token}").json()  # no login needed
    assert shared["lat"] == pytest.approx(12.3) and "email" not in str(shared)
    client.delete(f"/api/trips/{trip['id']}/share", headers=headers)
    assert client.get(f"/api/shared/{token}").status_code == 404
    assert weather_service.overrides == []

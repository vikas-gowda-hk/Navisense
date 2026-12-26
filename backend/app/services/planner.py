"""Trip planner. Works fully from rules and data; an AI service is optional and may
only reword the facts it is given."""
import json
import logging
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from app.core.clock import to_ist
from app.core.config import get_settings
from app.services.intelligence import IntelligenceEngine
from app.services.messages import pair

log = logging.getLogger("navisense.planner")

CHECKLIST = {
    "motorcycle": [("Helmets for rider and pillion", "ಸವಾರ ಮತ್ತು ಹಿಂಬದಿ ಸವಾರರಿಗೆ ಹೆಲ್ಮೆಟ್"),
                   ("Check brakes, chain and tyre pressure", "ಬ್ರೇಕ್, ಚೈನ್ ಮತ್ತು ಟೈರ್ ಗಾಳಿ ಪರೀಕ್ಷಿಸಿ")],
    "car": [("Check brakes, tyres and wipers", "ಬ್ರೇಕ್, ಟೈರ್ ಮತ್ತು ವೈಪರ್ ಪರೀಕ್ಷಿಸಿ"),
            ("Seat belts for everyone, back seat too", "ಹಿಂದಿನ ಸೀಟ್ ಸೇರಿ ಎಲ್ಲರಿಗೂ ಸೀಟ್ ಬೆಲ್ಟ್")],
    "bus": [("Check brakes and emergency exits", "ಬ್ರೇಕ್ ಮತ್ತು ತುರ್ತು ನಿರ್ಗಮನ ದ್ವಾರ ಪರೀಕ್ಷಿಸಿ"),
            ("Plan a driver break every 4 hours", "ಪ್ರತಿ 4 ಗಂಟೆಗೆ ಚಾಲಕರಿಗೆ ವಿರಾಮ ಕೊಡಿ")],
    "truck": [("Check brakes, load and reflectors", "ಬ್ರೇಕ್, ಲೋಡ್ ಮತ್ತು ರಿಫ್ಲೆಕ್ಟರ್ ಪರೀಕ್ಷಿಸಿ"),
              ("Plan a driver break every 4 hours", "ಪ್ರತಿ 4 ಗಂಟೆಗೆ ಚಾಲಕರಿಗೆ ವಿರಾಮ ಕೊಡಿ")],
}


def _clock(iso: str) -> str:
    return to_ist(datetime.fromisoformat(iso)).strftime("%I:%M %p").lstrip("0")


def _duration(minutes: int) -> dict:
    h, m = divmod(minutes, 60)
    return pair(f"{h} h {m} min" if h else f"{m} min", f"{h} ಗಂಟೆ {m} ನಿಮಿಷ" if h else f"{m} ನಿಮಿಷ")


def _join(names: list[dict], lang: str) -> str:
    return ", ".join(n[lang] for n in names)


def make_plan(db: Session, origin: str, destination: str, vehicle: str, preference: str, depart_at: datetime,
              stops: list[str]) -> dict:
    engine = IntelligenceEngine(db)
    result = engine.search(origin, destination, vehicle, depart_at, stops)
    route = next((o for o in result["options"] if preference in o["best_for"]), result["options"][0])
    departures = engine.departures(route["road_slugs"], origin, vehicle, depart_at)
    better = _better_departure(route, departures)
    names = {"origin": engine.network.place(origin).name, "destination": engine.network.place(destination).name}
    return {
        "origin": origin, "destination": destination, "stops": stops, "vehicle": vehicle, "preference": preference,
        "names": names, "route": route, "departures": departures, "better_departure": better,
        "sections": _sections(route, names, better), "checklist": _checklist(route, vehicle), "ai_summary": None}


def _better_departure(route: dict, departures: list[dict]) -> dict | None:
    """Suggests another hour only when it is clearly better."""
    usable = [d for d in departures if not d["blocked"] and not d["chosen"]]
    if not usable:
        return None
    best = min(usable, key=lambda d: d["risk"] + d["minutes"] / 30)
    if route["blocked"] or best["risk"] <= route["risk"] - 6:
        return best
    return None


def _sections(route: dict, names: dict, better: dict | None) -> list[dict]:
    """The readable summary. Every sentence is built from a value in `route`."""
    out, duration = [], _duration(route["minutes"])
    start, end = _clock(route["depart_at"]), _clock(route["arrive_at"])
    if route["blocked"]:
        out.append(("closure", pair("Do not start at this time. Part of this route is closed to your vehicle when you would reach it.",
                                    "ಈ ಸಮಯಕ್ಕೆ ಹೊರಡಬೇಡಿ. ನೀವು ತಲುಪುವ ವೇಳೆಗೆ ಈ ಮಾರ್ಗದ ಒಂದು ಭಾಗ ನಿಮ್ಮ ವಾಹನಕ್ಕೆ ಮುಚ್ಚಿರುತ್ತದೆ.")))
    out.append(("route", pair(
        f"Leave {names['origin']['en']} at {start} and reach {names['destination']['en']} at about {end}. The route is "
        f"{route['km']} km via {_join(route['via'], 'en')} and takes about {duration['en']}.",
        f"{start}ಕ್ಕೆ {names['origin']['kn']} ಬಿಟ್ಟರೆ ಸುಮಾರು {end}ಕ್ಕೆ {names['destination']['kn']} ತಲುಪಬಹುದು. "
        f"{_join(route['via'], 'kn')} ಮೂಲಕ {route['km']} ಕಿ.ಮೀ, ಸುಮಾರು {duration['kn']}.")))
    if better:
        out.append(("time", pair(
            f"A better time: leave at {_clock(better['depart_at'])}. The risk score would be {better['risk']} instead of {route['risk']}.",
            f"ಇನ್ನೂ ಒಳ್ಳೆಯ ಸಮಯ: {_clock(better['depart_at'])}ಕ್ಕೆ ಹೊರಡಿ. ಅಪಾಯದ ಅಂಕ {route['risk']} ಬದಲು {better['risk']} ಆಗುತ್ತದೆ.")))

    weather = [s["weather"] for s in route["segments"]]
    low, high = round(min(w["temperature_c"] for w in weather)), round(max(w["temperature_c"] for w in weather))
    rain, fog = max(w["rain_mm"] for w in weather), min(w["visibility_m"] for w in weather)
    live = set(route["sources"]["weather"]) == {"open-meteo"}
    note = pair("" if live else " This uses sample weather, not a live forecast.",
                "" if live else " ಇದು ಮಾದರಿ ಹವಾಮಾನ, ನಿಜವಾದ ಮುನ್ಸೂಚನೆ ಅಲ್ಲ.")
    if rain < 0.3 and fog >= 1000:
        text = pair(f"{low}–{high} °C with no rain expected on the way.", f"{low}–{high} °C, ದಾರಿಯಲ್ಲಿ ಮಳೆ ನಿರೀಕ್ಷೆ ಇಲ್ಲ.")
    elif rain >= 0.3:
        text = pair(f"{low}–{high} °C with rain of up to {rain:g} mm an hour on the way.",
                    f"{low}–{high} °C, ದಾರಿಯಲ್ಲಿ ಗಂಟೆಗೆ {rain:g} ಮಿ.ಮೀ ವರೆಗೆ ಮಳೆ ಬರಬಹುದು.")
    else:
        text = pair(f"{low}–{high} °C. Visibility may drop to about {round(fog, -2) or 50} m.",
                    f"{low}–{high} °C. ಗೋಚರತೆ ಸುಮಾರು {round(fog, -2) or 50} ಮೀ ವರೆಗೆ ಕಡಿಮೆಯಾಗಬಹುದು.")
    out.append(("weather", pair(text["en"] + note["en"], text["kn"] + note["kn"])))

    busy = max(route["segments"], key=lambda s: s["parts"]["traffic"])
    if busy["parts"]["traffic"] >= 35:
        out.append(("traffic", pair(
            f"Traffic is usually heaviest between km {busy['km_from']:g} and {busy['km_to']:g}, around {_clock(busy['eta'])}. "
            "This is the typical pattern for the hour, not a live measurement.",
            f"ಸಾಮಾನ್ಯವಾಗಿ ಕಿ.ಮೀ {busy['km_from']:g} ರಿಂದ {busy['km_to']:g} ನಡುವೆ, ಸುಮಾರು {_clock(busy['eta'])}ಕ್ಕೆ ಸಂಚಾರ ಹೆಚ್ಚು. "
            "ಇದು ಆ ಸಮಯದ ಸಾಮಾನ್ಯ ಮಾದರಿ, ನೇರ ಅಳತೆ ಅಲ್ಲ.")))
    for alert in route["alerts"]:
        out.append((alert["category"], alert["text"]["body"]))
    return [{"kind": kind, "text": text} for kind, text in out]


def _checklist(route: dict, vehicle: str) -> list[dict]:
    items = [pair(*item) for item in CHECKLIST[vehicle]]
    if route["ghats"]:
        items.append(pair("Phone signal can drop on ghats. Open the ghat page once before you leave to save the bends on your phone.",
                          "ಘಾಟ್‌ನಲ್ಲಿ ಸಿಗ್ನಲ್ ಇರದಿರಬಹುದು. ಹೊರಡುವ ಮೊದಲು ಘಾಟ್ ಪುಟ ತೆರೆದು ತಿರುವುಗಳ ಮಾಹಿತಿಯನ್ನು ಫೋನ್‌ನಲ್ಲಿ ಉಳಿಸಿಕೊಳ್ಳಿ."))
    if route["forests"]:
        items.append(pair("Fill fuel before the forest stretch, so that you do not have to stop inside.",
                          "ಅರಣ್ಯದೊಳಗೆ ನಿಲ್ಲದಂತೆ ಮೊದಲೇ ಇಂಧನ ತುಂಬಿಸಿಕೊಳ್ಳಿ."))
    if max(s["weather"]["rain_mm"] for s in route["segments"]) >= 1:
        items.append(pair("Carry rain gear.", "ಮಳೆ ಉಡುಪು ಇಟ್ಟುಕೊಳ್ಳಿ."))
    items.append(pair("Save 112, India's emergency number, on your phone.", "ಭಾರತದ ತುರ್ತು ಸಂಖ್ಯೆ 112 ಅನ್ನು ಫೋನ್‌ನಲ್ಲಿ ಉಳಿಸಿಕೊಳ್ಳಿ."))
    return items


def ai_summary(plan: dict, language: str) -> str | None:
    """Optional rewording by a language model. Returns None on any problem; the plan does not need it."""
    s = get_settings()
    if not (s.llm_base_url and s.llm_api_key and s.llm_model):
        return None
    facts = [section["text"][language] for section in plan["sections"]]
    prompt = ("Rewrite these trip facts as one friendly paragraph of at most 120 words in "
              f"{'Kannada' if language == 'kn' else 'simple English'}. Use only these facts. Do not add any traffic, weather, "
              "wildlife or road information. Keep every warning.\n" + json.dumps(facts, ensure_ascii=False))
    try:
        response = httpx.post(f"{s.llm_base_url.rstrip('/')}/chat/completions", timeout=20,
                              headers={"Authorization": f"Bearer {s.llm_api_key}"},
                              json={"model": s.llm_model, "messages": [{"role": "user", "content": prompt}]})
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip() or None
    except (httpx.HTTPError, KeyError, IndexError, ValueError, AttributeError) as exc:
        log.warning("AI summary skipped: %s", type(exc).__name__)
        return None

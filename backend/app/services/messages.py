"""Every sentence the backend writes, in English and Kannada side by side.

`say("wildlife_near", animal=..., road=...)` returns
{"title": {"en": ..., "kn": ...}, "body": {"en": ..., "kn": ...}}.
A parameter may be plain text or itself a {"en", "kn"} pair.
"""
VEHICLE = {
    "motorcycle": {"en": "motorcycle", "kn": "ಮೋಟಾರ್‌ಸೈಕಲ್"}, "car": {"en": "car", "kn": "ಕಾರು"},
    "bus": {"en": "bus", "kn": "ಬಸ್"}, "truck": {"en": "truck", "kn": "ಲಾರಿ"},
}
INCIDENT = {
    "congestion": {"en": "Traffic congestion", "kn": "ಸಂಚಾರ ದಟ್ಟಣೆ"}, "accident": {"en": "Accident", "kn": "ಅಪಘಾತ"},
    "breakdown": {"en": "Vehicle breakdown", "kn": "ಕೆಟ್ಟು ನಿಂತ ವಾಹನ"}, "closure": {"en": "Road closure", "kn": "ರಸ್ತೆ ಬಂದ್"},
    "construction": {"en": "Road construction", "kn": "ರಸ್ತೆ ಕಾಮಗಾರಿ"}, "bottleneck": {"en": "Traffic bottleneck", "kn": "ಕಿರಿದಾದ ರಸ್ತೆಯಲ್ಲಿ ದಟ್ಟಣೆ"},
    "diversion": {"en": "Road diversion", "kn": "ಮಾರ್ಗ ಬದಲಾವಣೆ"}, "blockage": {"en": "Traffic blockage", "kn": "ಸಂಚಾರ ತಡೆ"},
    "restriction": {"en": "Temporary restriction", "kn": "ತಾತ್ಕಾಲಿಕ ನಿರ್ಬಂಧ"}, "hazard": {"en": "Road hazard", "kn": "ರಸ್ತೆ ಅಪಾಯ"},
}
LARGE_ANIMAL = {"en": "large wild animal", "kn": "ದೊಡ್ಡ ಕಾಡುಪ್ರಾಣಿ"}  # used for sensitive species

_TEXT = {
    # ---- ghat roads -------------------------------------------------------------------
    "ghat_heavy_opposite": (
        "Large vehicle coming towards you", "ಎದುರಿನಿಂದ ದೊಡ್ಡ ವಾಹನ ಬರುತ್ತಿದೆ",
        "Warning: a {vehicle} is approaching the bend {distance} m ahead from the opposite direction. Reduce speed and proceed cautiously.",
        "ಎಚ್ಚರಿಕೆ: {distance} ಮೀ ಮುಂದಿನ ತಿರುವಿಗೆ ಎದುರು ದಿಕ್ಕಿನಿಂದ {vehicle} ಬರುತ್ತಿದೆ. ವೇಗ ಕಡಿಮೆ ಮಾಡಿ, ಎಚ್ಚರಿಕೆಯಿಂದ ಸಾಗಿ."),
    "ghat_opposite": (
        "Vehicle coming towards you", "ಎದುರಿನಿಂದ ವಾಹನ ಬರುತ್ತಿದೆ",
        "A {vehicle} is approaching the bend {distance} m ahead from the opposite direction. Keep left and slow down.",
        "{distance} ಮೀ ಮುಂದಿನ ತಿರುವಿಗೆ ಎದುರು ದಿಕ್ಕಿನಿಂದ {vehicle} ಬರುತ್ತಿದೆ. ಎಡಕ್ಕೆ ಇರಿ, ನಿಧಾನವಾಗಿ ಹೋಗಿ."),
    "ghat_stale": (
        "Old information about this bend", "ಈ ತಿರುವಿನ ಮಾಹಿತಿ ಹಳೆಯದು",
        "A {vehicle} was last reported near the bend {distance} m ahead {age} seconds ago. Its position now is unknown. Slow down and sound your horn.",
        "{distance} ಮೀ ಮುಂದಿನ ತಿರುವಿನ ಬಳಿ {age} ಸೆಕೆಂಡುಗಳ ಹಿಂದೆ {vehicle} ಇತ್ತು. ಈಗ ಎಲ್ಲಿದೆ ಎಂದು ತಿಳಿದಿಲ್ಲ. ನಿಧಾನಿಸಿ, ಹಾರ್ನ್ ಮಾಡಿ."),
    "ghat_no_data": (
        "Blind bend ahead", "ಮುಂದೆ ಕಾಣದ ತಿರುವು",
        "Blind bend in {distance} m. No participating vehicle is reporting from the other side. This does not mean the road is clear. Slow down, keep left and sound your horn.",
        "{distance} ಮೀ ಮುಂದೆ ಕಾಣದ ತಿರುವು ಇದೆ. ಆ ಕಡೆಯಿಂದ ಯಾವುದೇ ವಾಹನದ ಮಾಹಿತಿ ಬಂದಿಲ್ಲ. ಇದರರ್ಥ ರಸ್ತೆ ಖಾಲಿ ಇದೆ ಎಂದಲ್ಲ. ನಿಧಾನಿಸಿ, ಎಡಕ್ಕೆ ಇರಿ, ಹಾರ್ನ್ ಮಾಡಿ."),
    "ghat_wait": (
        "Consider waiting", "ಸ್ವಲ್ಪ ಕಾಯುವುದು ಒಳ್ಳೆಯದು",
        "If there is a wide, safe place on your side before the bend, consider waiting there until the {vehicle} has passed.",
        "ತಿರುವಿಗೆ ಮೊದಲು ನಿಮ್ಮ ಬದಿಯಲ್ಲಿ ಅಗಲವಾದ ಸುರಕ್ಷಿತ ಜಾಗವಿದ್ದರೆ, {vehicle} ಹಾದುಹೋಗುವವರೆಗೆ ಅಲ್ಲಿ ಕಾಯಿರಿ."),
    "ghat_route": (
        "Ghat road on this route", "ಈ ಮಾರ್ಗದಲ್ಲಿ ಘಾಟ್ ರಸ್ತೆ ಇದೆ",
        "{ghat} has {count} marked bends. Use low gear downhill, sound your horn and do not overtake on bends.",
        "{ghat}‌ನಲ್ಲಿ {count} ಗುರುತಿಸಿದ ತಿರುವುಗಳಿವೆ. ಇಳಿಜಾರಿನಲ್ಲಿ ಕಡಿಮೆ ಗೇರ್ ಬಳಸಿ, ಹಾರ್ನ್ ಮಾಡಿ, ತಿರುವುಗಳಲ್ಲಿ ಓವರ್‌ಟೇಕ್ ಮಾಡಬೇಡಿ."),
    # ---- wildlife -----------------------------------------------------------------------
    "wildlife_verified": (
        "Wildlife alert", "ಕಾಡುಪ್ರಾಣಿ ಎಚ್ಚರಿಕೆ",
        "A verified {animal} sighting has been reported near {road}. Reduce speed and follow forest authority instructions. Do not stop to look or take photos.",
        "{road} ಬಳಿ {animal} ಕಂಡುಬಂದಿದೆ ಎಂದು ದೃಢಪಟ್ಟಿದೆ. ವೇಗ ಕಡಿಮೆ ಮಾಡಿ, ಅರಣ್ಯ ಇಲಾಖೆಯ ಸೂಚನೆ ಪಾಲಿಸಿ. ನೋಡಲು ಅಥವಾ ಫೋಟೋ ತೆಗೆಯಲು ನಿಲ್ಲಿಸಬೇಡಿ."),
    "wildlife_unverified": (
        "Unconfirmed wildlife report", "ದೃಢಪಡದ ಕಾಡುಪ್ರಾಣಿ ವರದಿ",
        "Someone reported a {animal} near {road}. This is not verified yet. Drive slowly and stay alert.",
        "{road} ಬಳಿ {animal} ಕಂಡಿದೆ ಎಂದು ಒಬ್ಬರು ವರದಿ ಮಾಡಿದ್ದಾರೆ. ಇದು ಇನ್ನೂ ದೃಢಪಟ್ಟಿಲ್ಲ. ನಿಧಾನವಾಗಿ, ಎಚ್ಚರದಿಂದ ಚಲಿಸಿ."),
    "wildlife_forest": (
        "Forest road on this route", "ಈ ಮಾರ್ಗದಲ್ಲಿ ಅರಣ್ಯ ರಸ್ತೆ ಇದೆ",
        "The route passes through {forest}. Animals can cross at any time. Drive slowly, do not feed or approach animals, and stop only at authorised places.",
        "ಈ ಮಾರ್ಗ {forest} ಮೂಲಕ ಹೋಗುತ್ತದೆ. ಪ್ರಾಣಿಗಳು ಯಾವಾಗ ಬೇಕಾದರೂ ರಸ್ತೆ ದಾಟಬಹುದು. ನಿಧಾನವಾಗಿ ಚಲಿಸಿ, ಪ್ರಾಣಿಗಳ ಹತ್ತಿರ ಹೋಗಬೇಡಿ, ಅನುಮತಿ ಇರುವಲ್ಲಿ ಮಾತ್ರ ನಿಲ್ಲಿಸಿ."),
    # ---- weather ------------------------------------------------------------------------
    "weather_heavy_rain": (
        "Heavy rain expected", "ಭಾರೀ ಮಳೆ ಸಾಧ್ಯತೆ",
        "Heavy rain ({rain} mm an hour) is expected along {road} when you pass. Visibility may be reduced. Consider delaying your journey.",
        "ನೀವು {road}‌ನಲ್ಲಿ ಸಾಗುವಾಗ ಭಾರೀ ಮಳೆ (ಗಂಟೆಗೆ {rain} ಮಿ.ಮೀ) ಬರಬಹುದು. ರಸ್ತೆ ಸರಿಯಾಗಿ ಕಾಣದಿರಬಹುದು. ಪ್ರಯಾಣ ಮುಂದೂಡುವುದನ್ನು ಯೋಚಿಸಿ."),
    "weather_rain": (
        "Rain expected", "ಮಳೆ ಸಾಧ್ಯತೆ",
        "Rain ({rain} mm an hour) is expected along {road} when you pass. The road may be slippery.",
        "ನೀವು {road}‌ನಲ್ಲಿ ಸಾಗುವಾಗ ಮಳೆ (ಗಂಟೆಗೆ {rain} ಮಿ.ಮೀ) ಬರಬಹುದು. ರಸ್ತೆ ಜಾರಬಹುದು."),
    "weather_fog": (
        "Low visibility", "ಕಡಿಮೆ ಗೋಚರತೆ",
        "Fog or low visibility (about {visibility} m) is expected along {road}. Use low beam and keep more distance.",
        "{road}‌ನಲ್ಲಿ ಮಂಜು ಅಥವಾ ಕಡಿಮೆ ಗೋಚರತೆ (ಸುಮಾರು {visibility} ಮೀ) ಇರಬಹುದು. ಲೋ ಬೀಮ್ ಬಳಸಿ, ಮುಂದಿನ ವಾಹನದಿಂದ ಹೆಚ್ಚು ಅಂತರ ಇಡಿ."),
    "weather_storm": (
        "Thunderstorm expected", "ಗುಡುಗು ಸಹಿತ ಮಳೆ ಸಾಧ್ಯತೆ",
        "A thunderstorm is expected along {road}. Avoid stopping under trees and consider delaying your journey.",
        "{road}‌ನಲ್ಲಿ ಗುಡುಗು ಸಹಿತ ಮಳೆ ಬರಬಹುದು. ಮರಗಳ ಕೆಳಗೆ ನಿಲ್ಲಬೇಡಿ, ಪ್ರಯಾಣ ಮುಂದೂಡುವುದನ್ನು ಯೋಚಿಸಿ."),
    "weather_wind": (
        "Strong wind", "ಬಲವಾದ ಗಾಳಿ",
        "Wind of about {wind} km/h is expected along {road}. Riders and tall vehicles should slow down.",
        "{road}‌ನಲ್ಲಿ ಗಂಟೆಗೆ ಸುಮಾರು {wind} ಕಿ.ಮೀ ವೇಗದ ಗಾಳಿ ಬೀಸಬಹುದು. ಬೈಕ್ ಸವಾರರು ಮತ್ತು ಎತ್ತರದ ವಾಹನಗಳು ನಿಧಾನವಾಗಿ ಹೋಗಿ."),
    # ---- traffic and road status -----------------------------------------------------------
    "traffic_incident": (
        "{incident} ahead", "ಮುಂದೆ {incident}",
        "{incident} reported on {road}. Estimated time for traffic to improve: {low}–{high} minutes. This is an estimate, not a promise.",
        "{road}‌ನಲ್ಲಿ {incident} ವರದಿಯಾಗಿದೆ. ಸಂಚಾರ ಸುಧಾರಿಸಲು ಅಂದಾಜು {low}–{high} ನಿಮಿಷ ಬೇಕಾಗಬಹುದು. ಇದು ಅಂದಾಜು ಮಾತ್ರ."),
    "road_report": (
        "{incident} reported", "{incident} ವರದಿ",
        "{incident} on {road}, reported by a road user and approved by an administrator.",
        "{road}‌ನಲ್ಲಿ {incident}. ರಸ್ತೆ ಬಳಕೆದಾರರ ವರದಿ, ನಿರ್ವಾಹಕರು ಅನುಮೋದಿಸಿದ್ದಾರೆ."),
    "road_closed": (
        "Road closed", "ರಸ್ತೆ ಮುಚ್ಚಿದೆ",
        "{road} is reported closed. This route is not recommended.",
        "{road} ಮುಚ್ಚಿದೆ ಎಂದು ವರದಿಯಾಗಿದೆ. ಈ ಮಾರ್ಗ ಶಿಫಾರಸು ಮಾಡುವುದಿಲ್ಲ."),
    "gate_closed": (
        "You would arrive during closing hours", "ನೀವು ತಲುಪುವಾಗ ರಸ್ತೆ ಮುಚ್ಚಿರುತ್ತದೆ",
        "You would reach {road} at about {eta}. {rule}", "ನೀವು ಸುಮಾರು {eta}‌ಕ್ಕೆ {road} ತಲುಪುತ್ತೀರಿ. {rule}"),
    "gate_tight": (
        "Closing time is near", "ಮುಚ್ಚುವ ಸಮಯ ಹತ್ತಿರದಲ್ಲಿದೆ",
        "You would reach {road} at about {eta}, close to its closing time. Leave earlier to be safe. {rule}",
        "ನೀವು ಸುಮಾರು {eta}‌ಕ್ಕೆ {road} ತಲುಪುತ್ತೀರಿ. ಮುಚ್ಚುವ ಸಮಯ ಹತ್ತಿರದಲ್ಲಿದೆ, ಬೇಗ ಹೊರಡಿ. {rule}"),
    "vehicle_banned": (
        "Not allowed for your vehicle", "ನಿಮ್ಮ ವಾಹನಕ್ಕೆ ಅವಕಾಶವಿಲ್ಲ", "{road}: {rule}", "{road}: {rule}"),
    "road_restricted": ("Road restriction", "ರಸ್ತೆ ನಿರ್ಬಂಧ", "{road}: {rule}", "{road}: {rule}"),
    "outside_coverage": (
        "Part of this route is outside Karnataka", "ಈ ಮಾರ್ಗದ ಒಂದು ಭಾಗ ಕರ್ನಾಟಕದ ಹೊರಗಿದೆ",
        "Navisense does not have ghat, wildlife or rule data for {road}. Check locally before you travel.",
        "{road} ಬಗ್ಗೆ ಘಾಟ್, ಕಾಡುಪ್ರಾಣಿ ಅಥವಾ ನಿಯಮಗಳ ಮಾಹಿತಿ ನ್ಯಾವಿಸೆನ್ಸ್‌ನಲ್ಲಿ ಇಲ್ಲ. ಹೊರಡುವ ಮೊದಲು ಸ್ಥಳೀಯವಾಗಿ ವಿಚಾರಿಸಿ."),
    # ---- emergency -----------------------------------------------------------------------
    "sos_created": (
        "SOS is active", "ಎಸ್‌ಒಎಸ್ ಸಕ್ರಿಯವಾಗಿದೆ",
        "Your emergency event was recorded. Navisense has not contacted the police or an ambulance. Call 112 now if you need them.",
        "ನಿಮ್ಮ ತುರ್ತು ಘಟನೆ ದಾಖಲಾಗಿದೆ. ನ್ಯಾವಿಸೆನ್ಸ್ ಪೊಲೀಸ್ ಅಥವಾ ಆಂಬ್ಯುಲೆನ್ಸ್ ಅನ್ನು ಸಂಪರ್ಕಿಸಿಲ್ಲ. ಅಗತ್ಯವಿದ್ದರೆ ಈಗಲೇ 112ಕ್ಕೆ ಕರೆ ಮಾಡಿ."),
}


def pair(en: str, kn: str | None = None) -> dict[str, str]:
    return {"en": en, "kn": kn or en}


def say(code: str, **params) -> dict[str, dict[str, str]]:
    title_en, title_kn, body_en, body_kn = _TEXT[code]

    def fill(template: str, lang: str) -> str:
        text = template.format(**{k: v[lang] if isinstance(v, dict) else v for k, v in params.items()})
        return text[:1].upper() + text[1:]
    return {"title": {"en": fill(title_en, "en"), "kn": fill(title_kn, "kn")},
            "body": {"en": fill(body_en, "en"), "kn": fill(body_kn, "kn")}}

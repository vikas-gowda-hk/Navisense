"""Ready-made demonstrations. Positions are chainages in metres on a road (see docs/architecture.md)."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SimVehicle:
    category: str
    road: str
    start_m: float
    direction: int  # +1 or -1 along the road; uphill is +1 on ghats
    speed_kmh: float
    # Instead of start_m: begin so that the vehicle reaches the demo bend after this many seconds.
    # The bend is chosen from the real list of bends, so this also works after the road shape changes.
    bend_in_s: float | None = None


@dataclass(frozen=True)
class SimEvent:
    at_s: float
    action: str  # wildlife | incident | clear_incident | weather | sos
    args: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Scenario:
    code: str
    name: dict
    description: dict
    road: str  # the map opens here
    vehicles: tuple[SimVehicle, ...] = ()
    events: tuple[SimEvent, ...] = ()


GHAT = Scenario(
    "ghat_meeting", {"en": "Bus meets motorcycle on Charmadi Ghat", "kn": "ಚಾರ್ಮಾಡಿ ಘಾಟ್‌ನಲ್ಲಿ ಬಸ್ ಮತ್ತು ಬೈಕ್ ಎದುರಾಗುವುದು"},
    {"en": "A motorcycle climbs while a bus and a truck come down the same narrow bends.",
     "kn": "ಬೈಕ್ ಮೇಲಕ್ಕೆ ಹತ್ತುವಾಗ ಅದೇ ಕಿರಿದಾದ ತಿರುವುಗಳಲ್ಲಿ ಬಸ್ ಮತ್ತು ಲಾರಿ ಇಳಿದು ಬರುತ್ತವೆ."},
    "charmadi-ghat",
    (SimVehicle("motorcycle", "charmadi-ghat", 0, 1, 30, bend_in_s=34), SimVehicle("bus", "charmadi-ghat", 0, -1, 22, bend_in_s=38),
     SimVehicle("car", "charmadi-ghat", 0, 1, 27, bend_in_s=80), SimVehicle("truck", "charmadi-ghat", 0, -1, 18, bend_in_s=100),
     SimVehicle("car", "charmadi-ghat", 14_500, -1, 28)))

WILDLIFE = Scenario(
    "elephant_crossing", {"en": "Elephant near the Bandipur road", "kn": "ಬಂಡೀಪುರ ರಸ್ತೆ ಬಳಿ ಆನೆ"},
    {"en": "A verified elephant report reaches vehicles that are driving towards it. A second report stays unverified.",
     "kn": "ದೃಢಪಟ್ಟ ಆನೆ ವರದಿ ಅದರ ಕಡೆಗೆ ಹೋಗುತ್ತಿರುವ ವಾಹನಗಳಿಗೆ ತಲುಪುತ್ತದೆ. ಎರಡನೇ ವರದಿ ದೃಢಪಡದೆ ಉಳಿಯುತ್ತದೆ."},
    "gpt-bandipur",
    (SimVehicle("car", "gpt-bandipur", 3000, 1, 40), SimVehicle("motorcycle", "gpt-bandipur", 1800, 1, 38),
     SimVehicle("truck", "gpt-bandipur", 17_000, -1, 34), SimVehicle("bus", "gpt-moolehole", 4000, 1, 38)),
    (SimEvent(6, "wildlife", {"species": "elephant", "road": "gpt-bandipur", "chainage_m": 9000, "reporter": "administrator"}),
     SimEvent(14, "wildlife", {"species": "deer", "road": "gpt-moolehole", "chainage_m": 13_000, "reporter": "traveller"})))

TRAFFIC = Scenario(
    "highway_accident", {"en": "Accident on the Bengaluru–Mysuru Expressway", "kn": "ಬೆಂಗಳೂರು–ಮೈಸೂರು ಎಕ್ಸ್‌ಪ್ರೆಸ್‌ವೇನಲ್ಲಿ ಅಪಘಾತ"},
    {"en": "Two of three lanes are blocked and a queue grows. Later the lanes reopen and the queue shrinks. One second equals one minute.",
     "kn": "ಮೂರರಲ್ಲಿ ಎರಡು ಲೇನ್ ಮುಚ್ಚಿ ವಾಹನಗಳ ಸಾಲು ಬೆಳೆಯುತ್ತದೆ. ನಂತರ ಲೇನ್ ತೆರೆದು ಸಾಲು ಕಡಿಮೆಯಾಗುತ್ತದೆ. ಒಂದು ಸೆಕೆಂಡ್ = ಒಂದು ನಿಮಿಷ."},
    "blr-mys-expressway",
    (SimVehicle("car", "blr-mys-expressway", 52_000, 1, 80), SimVehicle("bus", "blr-mys-expressway", 49_000, 1, 68),
     SimVehicle("truck", "blr-mys-expressway", 55_500, 1, 55), SimVehicle("car", "blr-mys-expressway", 70_000, -1, 85)),
    (SimEvent(4, "incident", {"kind": "accident", "road": "blr-mys-expressway", "chainage_m": 58_000, "severity": 2,
                              "lanes_total": 3, "lanes_blocked": 2, "inflow_vph": 2300, "outflow_vph": 1250, "queue_m": 300,
                              "speed_kmh": 12}),
     SimEvent(45, "clear_incident")))

WEATHER = Scenario(
    "monsoon_shiradi", {"en": "Heavy rain and fog on Shiradi Ghat", "kn": "ಶಿರಾಡಿ ಘಾಟ್‌ನಲ್ಲಿ ಭಾರೀ ಮಳೆ ಮತ್ತು ಮಂಜು"},
    {"en": "The weather changes and route scores across Shiradi change with it.",
     "kn": "ಹವಾಮಾನ ಬದಲಾದಂತೆ ಶಿರಾಡಿ ಮಾರ್ಗಗಳ ಅಂಕಗಳೂ ಬದಲಾಗುತ್ತವೆ."},
    "shiradi-ghat",
    (SimVehicle("truck", "shiradi-ghat", 8000, 1, 20), SimVehicle("bus", "shiradi-ghat", 10_200, -1, 25),
     SimVehicle("car", "shiradi-ghat", 7000, 1, 30)),
    (SimEvent(3, "weather", {"road": "shiradi-ghat", "kind": "heavy_rain"}),))

EMERGENCY = Scenario(
    "agumbe_sos", {"en": "SOS after a breakdown on Agumbe Ghat", "kn": "ಆಗುಂಬೆ ಘಾಟ್‌ನಲ್ಲಿ ವಾಹನ ಕೆಟ್ಟು ಎಸ್‌ಒಎಸ್"},
    {"en": "A rider raises an SOS. No real message is sent; the event page shows each step.",
     "kn": "ಸವಾರರೊಬ್ಬರು ಎಸ್‌ಒಎಸ್ ಕಳುಹಿಸುತ್ತಾರೆ. ನಿಜವಾದ ಸಂದೇಶ ಹೋಗುವುದಿಲ್ಲ; ಪ್ರತಿ ಹಂತ ಪುಟದಲ್ಲಿ ಕಾಣುತ್ತದೆ."},
    "agumbe-ghat",
    (SimVehicle("motorcycle", "agumbe-ghat", 4200, 1, 0), SimVehicle("car", "agumbe-ghat", 2000, 1, 24),
     SimVehicle("bus", "agumbe-ghat", 7500, -1, 18)),
    (SimEvent(4, "sos", {"road": "agumbe-ghat", "chainage_m": 4200}),))

EVERYTHING = Scenario(
    "full_demo", {"en": "Everything at once", "kn": "ಎಲ್ಲವೂ ಒಟ್ಟಿಗೆ"},
    {"en": "Ghat traffic, an elephant report, an accident and heavy rain together.",
     "kn": "ಘಾಟ್ ಸಂಚಾರ, ಆನೆ ವರದಿ, ಅಪಘಾತ ಮತ್ತು ಭಾರೀ ಮಳೆ ಒಟ್ಟಿಗೆ."},
    "charmadi-ghat", GHAT.vehicles + WILDLIFE.vehicles + TRAFFIC.vehicles + WEATHER.vehicles,
    WILDLIFE.events + TRAFFIC.events + WEATHER.events)

SCENARIOS = {s.code: s for s in (GHAT, WILDLIFE, TRAFFIC, WEATHER, EMERGENCY, EVERYTHING)}

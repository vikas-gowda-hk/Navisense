# Testing

## Backend

The tests need the database from `docker compose up -d db`. They use their own database, `navisense_test`, and never call the internet.

```
backend\.venv\Scripts\activate        (macOS and Linux: source backend/.venv/bin/activate)
python -m pytest                       all tests
python -m pytest tests/test_ghat.py    one file
python -m pytest -k gate -v            tests with "gate" in the name
```

Another database: set `TEST_DATABASE_URL`. Its name must end with `_test`, because the tests empty it.

| File | What it proves |
| --- | --- |
| `test_auth_and_roles.py` | Register, login, logout, reset, hashing, rate limit, permissions of every role |
| `test_ghat.py` | Opposing vehicles, old data, direction on hairpins, and that no "clear" answer exists |
| `test_routes_and_risk.py` | The formula, vehicle bans, gate times, monsoon ban, closures, planner |
| `test_wildlife_and_reports.py` | Trust, expiry, hidden places, review, duplicates, safe photos |
| `test_traffic_weather_emergency.py` | Recovery range, weather fallback, honest SOS results, sharing |
| `test_gps_and_simulation.py` | Consent, privacy, every scenario, pause and stop |
| `test_demo_privacy.py` | The public demo administrator sees no real people |

## Clicking through the app

With the app running:

```
pip install playwright
playwright install chromium
python tests/e2e/smoke.py http://localhost:5173
```

It registers a user, plans and shares a trip, sends reports, holds the SOS button, reviews the reports, runs three simulations and saves new screenshots to `docs/screenshots`. Run it once on your computer: your screenshots will then show the real map.

## Frontend, style and model

```
cd frontend && npm run build           type check and build
pip install ruff && ruff check .       Python style
python -m ml.train                     trains the model again and prints its errors
```

GitHub runs the tests, the style check and the build on every push (`.github/workflows/ci.yml`).

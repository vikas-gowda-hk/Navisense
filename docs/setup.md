# Setup

## 1. Install three programs

1. [Docker Desktop](https://www.docker.com/products/docker-desktop). Start it and wait until it says "running". It holds only the database.
2. [Python 3.12 or newer](https://www.python.org/downloads/). On Windows tick **Add python.exe to PATH**.
3. [Node.js 22 or newer](https://nodejs.org) (LTS).

## 2. Set up (once)

Open the project folder in VS Code, then **Terminal → New Terminal**:

```
python scripts/setup.py
```

This creates `.env` with a random secret key, starts the database, installs all packages, creates the tables, downloads real road shapes from OpenStreetMap (about two minutes) and loads the Karnataka data.

## 3. Start (every time)

```
python scripts/start.py
```

Open <http://localhost:5173>. Press Ctrl+C in the terminal to stop. The API documentation is at <http://localhost:8000/docs>.

| Demo login | Password |
| --- | --- |
| `traveller@navisense.demo` | `Navisense@123` |
| `contributor@navisense.demo` | `Navisense@123` |
| `reporter@navisense.demo` | `Navisense@123` |
| `fleet@navisense.demo` | `Navisense@123` |
| `admin@navisense.demo` | `Navisense@123` |

## A five-minute demo

1. Log in with **Continue as Administrator**, open **Simulation** and start the Charmadi Ghat scenario.
2. Press **Open the driver's view**. After about 15 seconds the motorcycle is warned about the bus, and slows down.
3. Press **ಕನ್ನಡ** at the top. Everything changes to Kannada.
4. Open **Trip planner**: Mysuru to Ooty, 8 pm. The Bandipur gate would be closed. Press **Use this time**.
5. Open **Routes**: Bengaluru to Mangaluru, first by car and then by truck. The truck is told why Charmadi is not possible.

## Your own administrator

```
cd backend
.venv\Scripts\activate                 (macOS and Linux: source .venv/bin/activate)
cd ..
python -m database.seed_db --admin-email you@example.com --admin-password "YourPassword1"
```

## Settings in `.env`

| Name | Meaning |
| --- | --- |
| `SECRET_KEY` | Signs the logins. Keep it secret. |
| `DATABASE_URL` | Address of PostgreSQL |
| `DEMO_MODE` | `true` shows the demo logins. Use `false` for real users. |
| `WEATHER_PROVIDER` | `open-meteo` (no key needed) or `sample` |
| `SMTP_…` | Email for SOS, alerts and password reset. Without it nothing is sent, and the app says so. |
| `LLM_…` | Optional AI rewording of trip summaries |

Another map provider: set `VITE_MAP_TILE_URL` and `VITE_MAP_ATTRIBUTION` in `frontend/.env`. Without any map tiles the app shows its built-in Karnataka outline.

## Doing it by hand

```
docker compose up -d db
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
cd ..
python scripts/fetch_road_geometry.py
python -m database.seed_db
cd backend
uvicorn app.main:app --reload
```

In a second terminal:

```
cd frontend
npm install
npm run dev
```

Everything in Docker: `docker compose --profile full up -d --build`, then <http://localhost:8080>.

## If something goes wrong

| Message | What to do |
| --- | --- |
| `docker was not found` or `cannot connect to the Docker daemon` | Start Docker Desktop and wait until it is running. |
| `The database did not answer` | Run `docker compose logs db`. If port 5433 is in use, change it in `docker-compose.yml` and in `.env`. |
| `running scripts is disabled` when activating `.venv` | In PowerShell: `Set-ExecutionPolicy -Scope Process Bypass`, then try again. `scripts/setup.py` does not need this. |
| "Background map not available" | The map server could not be reached. Check your internet connection. |
| "Sample weather" | Open-Meteo could not be reached. The app tries again after five minutes. |
| GPS does not work on your phone | Browsers allow GPS only on `https://` or `localhost`. Use the deployed version. |

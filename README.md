<p align="center"><img src="docs/logo.svg" width="72" alt=""></p>
<h1 align="center">Navisense</h1>
<p align="center">A bilingual road safety prototype for Karnataka · English and Kannada</p>
<p align="center">Vikas Gowda H K · <a href="https://www.linkedin.com/in/vikasgowdahk">LinkedIn</a></p>

**How can a rider tell whether a bus is approaching a blind bend?** Navisense uses GPS updates from participating vehicles to estimate how far apart they are along the road. The Charmadi Ghat simulation shows a rider receiving a warning while the bus is still out of sight.

![Charmadi Ghat simulation showing a bus approaching a motorcycle from 190 metres away](docs/screenshots/ghat_warning.png)

> This is a demonstration. Vehicles without a shared GPS signal are invisible to the system. Missing data never means a road is clear. Do not rely on the prototype for driving decisions or emergency response.

[Run locally](#run-it) · [Warning logic](backend/app/services/ghat.py) · [Test cases](tests/test_ghat.py) · [Architecture](docs/architecture.md)

## Design decisions

- **Blind bends.** A hairpin can reverse a vehicle’s compass heading while it continues uphill. Navisense tracks progress along the road to distinguish approaching vehicles from those moving in the same direction.
- **Trip planning.** The planner checks sample gate hours against the expected arrival time at each gate. A Mysuru–Ooty demo shows how starting earlier can change the result.
- **Wildlife privacy.** Public reports show the affected road segment and withhold the precise location of the sighting.
- **Traffic recovery.** The [saved evaluation](ml/models/metrics.json) covers a synthetic dataset of 12,000 records. The gradient boosting model’s median prediction had a mean absolute error of 18.3 minutes on the test split, compared with 25.2 minutes for the queue formula. Field accuracy remains unknown.

| Trip planner finds a closed gate | Kannada on a phone |
| --- | --- |
| ![Trip planner](docs/screenshots/planner_closed_gate.png) | <img src="docs/screenshots/mobile_ghat_kannada.png" width="260" alt="Ghat warning in Kannada"> |

## The eight modules

| Module | What it does |
| --- | --- |
| Route advisor | Fastest, safest and balanced routes for motorcycle, car, bus and truck |
| Ghat intelligence | Vehicles, direction and blind-bend warnings on Charmadi, Shiradi, Agumbe, Bisle and Sampaje ghats |
| Wildlife safety | Reports with trust levels, review, automatic expiry and hidden exact places |
| Weather | Risk by road segment and hour, from Open-Meteo |
| Traffic | Incidents and a recovery range from a machine-learning model |
| Community reports | Road reports with photo, duplicate detection and approval |
| Trip planner | Departure suggestions, saved trips and shareable plans |
| Emergency | SOS to trusted contacts, with an honest delivery status, and a 112 call button |

One engine (`backend/app/services/intelligence.py`) connects them all. There are also dashboards for administrators and fleet operators, live updates and a simulator.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop), [Python 3.12 or newer](https://www.python.org/downloads/) and [Node.js 22 or newer](https://nodejs.org).

```
python scripts/setup.py     # once
python scripts/start.py     # every time
```

Open <http://localhost:5173>, choose **Log in**, then **Continue as Administrator**. Open **Simulation**, start "Bus meets motorcycle on Charmadi Ghat" and open the driver's view. More help: [docs/setup.md](docs/setup.md).

## Technology

**Frontend:** React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, Leaflet, Recharts, installable as an app
**Backend:** Python, FastAPI, SQLAlchemy, Pydantic, WebSockets, JWT, Argon2
**Data:** PostgreSQL with PostGIS, Alembic, Shapely, NetworkX
**Machine learning:** scikit-learn (quantile gradient boosting, compared with a formula and a Random Forest)
**Quality:** pytest, a Playwright click-through test, Ruff, GitHub Actions, Docker

```mermaid
flowchart LR
  subgraph Inputs
    GPS[Vehicle GPS] & REP[User reports] & WX[Weather] & RULES[Road rules] & SIM[Simulator]
  end
  Inputs --> ENGINE[Intelligence engine]
  DB[(PostgreSQL + PostGIS)] <--> ENGINE
  ML[Recovery model] --> ENGINE
  ENGINE --> ROUTES[Scored routes] & ALERTS[Relevant alerts] & DASH[Dashboards]
  ALERTS -- WebSocket --> APP[React app]
  ROUTES & DASH --> APP
```

## Folders

| Folder | Contents |
| --- | --- |
| `backend/app` | `api` (endpoints), `services` (logic), `repositories` (queries), `models` (tables), `schemas` (validation), `core` |
| `frontend/src` | `pages`, `components`, `context`, `lib` |
| `ml` | Synthetic data, training and prediction |
| `simulation` | Scenarios and the demonstration engine |
| `database` | Karnataka data, seeding and `schema.sql` |
| `tests` | Backend tests and `e2e/smoke.py` |
| `deployment`, `scripts`, `docs` | Docker files, setup scripts and documentation |

## Documentation

[Project report](docs/project-report.md) · [Architecture and diagrams](docs/architecture.md) · [Risk score](docs/risk-scoring.md) · [API](docs/api.md) · [Setup](docs/setup.md) · [Testing](docs/testing.md) · [Deployment](docs/deployment.md) · [Interview guide](docs/interview-guide.md)

## Known limits

Navisense is a portfolio project, not a certified safety system. It has no live government, police, forest department or traffic feed. Ghat warnings cover only vehicles that share GPS. The traffic model learned from synthetic data. Road rules come from press reports and court papers and must be confirmed. The full list is in the [project report](docs/project-report.md#limitations-and-assumptions).

Map data © OpenStreetMap contributors. Weather by [Open-Meteo](https://open-meteo.com) (CC BY 4.0). Karnataka outline by [DataMeet](https://github.com/datameet/maps) (CC BY 4.0).

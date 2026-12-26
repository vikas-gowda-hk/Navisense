# Architecture

## Overview

```mermaid
flowchart TB
  subgraph Browser
    UI[React pages] --> Q[TanStack Query cache]
    UI --> L[Live context]
    SW[Service worker: app shell and ghat bends offline]
  end
  Q -- REST /api --> API[FastAPI routers]
  L -- WebSocket /ws --> HUB[Realtime hub]
  API --> S[Services]
  S --> E[IntelligenceEngine]
  E --> N[RoadNetwork in memory] & R[risk.py] & W[weather.py] & T[traffic.py]
  T --> M[Recovery model]
  S --> LF[LiveFleet in memory]
  SIMU[Simulator] -- same GPS pipeline --> S
  S --> NOTE[Notifications] --> HUB
  NOTE --> MAIL[SMTP, optional]
  S --> DB[(PostgreSQL + PostGIS)]
  W --> OM[Open-Meteo]
```

**Layers.** `api` checks input and permission. `services` hold the rules. `repositories` hold shared queries. `models` are the tables.

## Decisions worth explaining

| Decision | Why |
| --- | --- |
| Chainage (metres along the road) instead of compass heading | On hairpins the compass turns all the time. Progress along the road does not. |
| Search near the last known position first | Two arms of a hairpin can be closer than the GPS error. Without this, a vehicle could "jump" to the other arm. |
| Rules checked at the arrival time | A gate that closes at 9 pm matters when you reach it, not when you leave home. |
| Dangers combined by "taking bites" instead of a weighted average | An average hides one severe danger behind four calm values. |
| The simulator sends GPS through the normal pipeline | A demo then tests the real code. The simulator cannot fake a warning. |
| Live positions in memory, thinned history in the database | One-second updates do not belong in a table. History is kept for 24 hours. |
| A range for traffic recovery | One exact time would be a false promise. |
| Shared demo administrator sees no real people | Demo passwords are public. |

## Ghat warning, step by step

```mermaid
sequenceDiagram
  participant P as Phone or simulator
  participant G as gps.ingest
  participant H as ghat.evaluate
  participant D as Driver
  P->>G: position, speed, accuracy
  G->>G: find road, chainage and direction
  G->>H: this vehicle + others on the road
  alt opposing vehicle, data newer than 10 s
    H-->>D: vehicle type, distance, confidence, advice to wait
  else data 10–60 s old
    H-->>D: "last reported N seconds ago, position now unknown"
  else nothing reported
    H-->>D: "No data. This does not mean the road is clear."
  end
```

## Use cases

```mermaid
flowchart LR
  T((Traveller)) --> A[Compare routes] & B[Plan, save and share a trip] & C[Report animal or road problem] & D[Send SOS]
  V((Vehicle contributor)) --> F[Share GPS in drive mode] & A
  R((Verified reporter)) --> C
  O((Fleet operator)) --> I[Watch own vehicles]
  AD((Administrator)) --> J[Review reports] & K[Edit bends, rules and weights] & X[Run simulation] & U[Manage users]
```

## Data flow

```mermaid
flowchart LR
  U[User] -->|trip request| P1[1 Find paths]
  P1 -->|candidates| P2[2 Score segments]
  D1[(Roads, rules, bends)] --> P1 & P2
  D2[(Reports, incidents)] --> P2
  X1[Open-Meteo] --> P2
  P2 -->|options and reasons| U
  V[Vehicle] -->|GPS| P3[3 Locate and evaluate]
  P3 -->|warning| V
  P3 -->|thinned points| D3[(Positions, 24 h)]
  U -->|report| P4[4 Check trust and duplicates]
  P4 --> D2
  A[Administrator] -->|review| P5[5 Verify and announce]
  D2 --> P5
  P5 -->|alert to matching trips| U
```

## Database

29 tables, plus PostGIS and Alembic system tables. The main ones:

```mermaid
erDiagram
  roles ||--o{ users : has
  users ||--o{ vehicles : owns
  users ||--o| fleet_operators : is
  fleet_operators ||--o{ vehicles : runs
  vehicles ||--o{ vehicle_positions : records
  places ||--o{ roads : "starts / ends"
  roads ||--|{ road_segments : "is split into"
  roads ||--o{ blind_turns : has
  roads ||--o{ road_rules : has
  ghat_zones |o--o{ roads : contains
  forest_zones |o--o{ roads : contains
  wildlife_species ||--o{ wildlife_reports : names
  users |o--o{ wildlife_reports : sends
  roads |o--o{ wildlife_reports : near
  users |o--o{ community_reports : sends
  roads |o--o{ community_reports : near
  roads ||--o{ traffic_incidents : on
  users ||--o{ trips : plans
  users ||--o{ notifications : receives
  users ||--o{ emergency_contacts : saves
  users ||--o{ emergency_events : raises
  emergency_events ||--o{ emergency_deliveries : tried
  users |o--o{ verification_records : decides
  users |o--o{ audit_logs : causes
```

In this schema a "route" is a list of `roads`, and `road_segments` are the route segments. The complete SQL is in [`database/schema.sql`](../database/schema.sql).

## Security

- Passwords are hashed with Argon2. Tokens are JWTs that can be revoked at logout.
- The role is read from the database on every request, so a changed role works at once.
- Every request body is validated. Unknown fields are refused. SQLAlchemy sends values separately from SQL.
- Photos are size-limited, decoded, resized and saved again, which removes hidden data and GPS tags.
- Login, registration, reports and SOS are rate-limited.
- Reset and sharing links are random. Only their hashes are stored, and they expire.
- GPS needs consent, is public only on ghats, and uses code names. Number plates are never asked for.
- Secrets live in `.env`, never in the frontend.

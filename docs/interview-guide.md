# Interview guide

Read this before you show the project. Run each demo yourself and open the file it names. Say only what you can explain.

## One minute

> "Navisense is a road safety platform for Karnataka. Normal map apps choose the fastest route. Mine also checks weather, wildlife, ghat roads and closing times for the moment you reach each place. The part I like most is the ghat module: when two vehicles approach the same blind bend, each driver is warned. It never says the road is clear, because it only sees vehicles that share GPS. It is built with React, FastAPI and PostGIS, and it works in Kannada."

## Questions you will probably get

**How do you know the direction of a vehicle on a hairpin?**
I do not use the compass. I convert each GPS point into chainage, the distance along the road. If chainage grows, the vehicle goes uphill. → `gps.py`, `ghat.py`

**GPS is wrong by several metres. What if it matches the wrong arm of a hairpin?**
I search near the last known position first. The whole road is searched only if that fails. → `RoadLine.locate` in `geo.py`

**What if there is no vehicle data?**
The answer is "no data", and the text says this does not mean the road is clear. There is no "clear" state, and a test protects this. → `test_ghat.py`

**Why not a weighted average for risk?**
It hides one severe danger behind several calm values. I multiply the remaining safety instead, and I also count the worst segment. → `risk.py`

**Is the traffic model accurate?**
Only on synthetic data. I built a small queue simulation, trained on it, and compared three methods: a formula (average error 25.2 minutes), Random Forest (19.7) and gradient boosting (18.3). These numbers say nothing about real roads. The pipeline is ready for real data. → `ml/`

**Why a range and not one number?**
Nobody knows when a crash will be cleared. I use quantile models for 20% and 80%, then widen the range using rows the model has not seen.

**What would break with many users?**
Live vehicles and the rate limiter are in memory, so I can run only one process. Next I would move them to Redis with pub/sub.

**How do you protect privacy?**
GPS is off until you agree, is public only on ghats, uses code names, and is deleted after 24 hours. Tiger and leopard reports appear only as "large wild animal" on a stretch of road.

**What was difficult?**
Choose a true story from your own work with the code. Good ones: finding out why alternatives were only silly detours (`_different` and `_similar` in `intelligence.py`), or why the demo administrator had to be restricted.

**Did you use AI tools?**
Say yes, honestly. Then explain a part in your own words and change something live, for example the strength of a danger in `risk.py`. That shows real understanding.

## Before the interview

- [ ] Open the live link a few minutes early, because the free server sleeps.
- [ ] Practise the five-minute demo in [setup.md](setup.md).
- [ ] Read `intelligence.py`, `ghat.py`, `gps.py` and `risk.py` until you can explain them without notes.
- [ ] Make one change of your own, for example a new road or a new animal, and commit it.

## Resume lines

Use only what you can explain:

- Built Navisense, a bilingual (English and Kannada) road safety platform for Karnataka with React, TypeScript, FastAPI and PostGIS.
- Designed blind-bend warnings for ghat roads that work out direction from progress along the road, with data age and confidence shown.
- Wrote a route engine that checks weather, wildlife, traffic and closing times for the arrival time at each road segment.
- Added a WebSocket simulator, role-based access, 100+ automated tests and CI with GitHub Actions.

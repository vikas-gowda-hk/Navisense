# Project report

## Abstract

Navisense is a web application that helps people travel more safely in Karnataka. It joins route planning, ghat road warnings, wildlife alerts, weather, traffic estimates, community reports, trip planning and emergency help in one system with one login, one map and one database. A central engine scores every part of a route for the time the traveller will reach it. On ghat roads it compares the positions of vehicles that share GPS and warns a driver when another vehicle approaches the same blind bend. The interface works in English and Kannada. A built-in simulator demonstrates every feature without real vehicles, and all simulated data is labelled.

## Problem statement

- Ghat roads have narrow, blind bends. Two drivers coming from opposite sides cannot see each other.
- Animals cross forest roads without warning, and forest roads close at night at fixed times.
- Rules depend on the vehicle, the hour and the month. They are spread over news reports and orders.
- Common map apps choose mainly by time. Travellers must check weather, closures and wildlife separately.

## Objectives

1. Compare routes by time and by safety, for different vehicles.
2. Warn about opposing vehicles at blind bends, without ever claiming that a road is clear.
3. Collect, check and expire wildlife and road reports, and send them only to people they concern.
4. Predict a range for how long a jam may last.
5. Work in English and Kannada, on phones and computers.
6. Label every estimate, sample and simulation.

## Existing system and proposed system

| Existing situation | Navisense |
| --- | --- |
| Separate apps for maps, weather and news | One application and one engine |
| Routes chosen mainly by time | Time and safety, with reasons for each score |
| Closing times found only at the gate | Rules checked for your arrival time and vehicle |
| No knowledge of vehicles behind a bend | Warnings from vehicles that share GPS |
| Wildlife news on social media, with exact places | Trust levels, expiry and hidden exact places |
| Often English only | English and Kannada |

## Modules

**1. Route advisor.** The road network is a graph of 58 places and 73 roads. The engine finds several paths, removes pointless detours, and scores each segment. A blocked route is shown with the reason but never recommended.

**2. Ghat intelligence.** Bends are found from the shape of the road and can be corrected by an administrator. For each vehicle the service finds the next bend, looks for vehicles coming from the other side, and reports data age and confidence.

**3. Wildlife safety.** A report starts as unverified, under review or verified, depending on who sent it. Independent reports raise its confidence. Each animal has its own expiry time.

**4. Weather.** Open-Meteo forecasts are read for each road segment and hour. If the service cannot be reached, labelled sample weather is used.

**5. Traffic.** Typical daily patterns plus reported incidents. A gradient-boosting model gives a 20–80% range for recovery time.

**6. Community reports.** Categories, photo, location and approval. PostGIS finds likely duplicates within 500 m and 3 hours.

**7. Trip planner.** Builds a readable plan from the engine's facts and scans other departure times. An AI service is optional and may only reword the facts.

**8. Emergency.** A button that must be held, email to trusted contacts, and the true result for each contact. It always tells people to call 112.

## Limitations and assumptions

- **No official feeds.** There is no live connection to police, forest, transport or traffic authorities.
- **Only participating vehicles are visible.** A bus without Navisense cannot be seen. This is why the app never says "clear".
- **Phone signal is weak on many ghats.** Saved bends still work with GPS alone, but opposing vehicles cannot be shown offline.
- **It is a web app.** Browsers stop GPS when the screen locks, so drive mode must stay open.
- **Road shapes are samples** until `scripts/fetch_road_geometry.py` has run. Distances are approximate.
- **Bends are found by geometry.** They are candidates, not a road survey.
- **Traffic levels are a model of a normal day.** The recovery model learned from synthetic data only.
- **Rules may be out of date.** Each has a source and date. The Charmadi truck rule, for example, comes from a 2021 report.
- **Risk weights are design choices,** not scientific results. See [risk-scoring.md](risk-scoring.md).
- **SOS uses email.** SMS needs a paid provider and sender registration in India.
- **One server process.** Live vehicles are kept in memory. Growing further needs Redis.

## Future enhancements

- A native Android app with background GPS and push notifications.
- Agreements with bus operators for real GPS on one ghat, and with the forest department for verified sightings.
- Roadside signs or sensors at the most dangerous bends, which would also cover vehicles without the app.
- Retraining the traffic model with real, consented data.
- Phone-to-phone warnings without a mobile network.
- More roads: add a line to `database/seed/network.json` and seed again.

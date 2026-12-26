# The risk score

> The score helps to compare routes. It is not a scientifically validated safety measurement.

## Formula

Each route is split into segments: 1 km on ghats, 5 km in forests, 10 km elsewhere. Each segment gets five values from 0 to 100, for the time the traveller reaches it.

```
segment risk = 100 × (1 − (1 − s₁c₁)(1 − s₂c₂)(1 − s₃c₃)(1 − s₄c₄)(1 − s₅c₅))
route risk   = 0.6 × average segment risk (weighted by time) + 0.4 × worst segment risk
safety score = 100 − route risk
```

`c` is a danger as a share of 1 and `s` is its strength. Each danger takes a bite out of the safety that is left.

| Danger | Strength | Where the value comes from |
| --- | --- | --- |
| Weather | 0.70 | Rain, visibility and wind, ×1.3 on ghats and forest roads |
| Ghat road | 0.65 | Bends and hairpins per km, night, vehicle type, vehicles present |
| Wildlife | 0.60 | Forest and hour, or an active report × its confidence, fading with age |
| Restriction | 0.60 | 100 closed, 60 restricted, 45 close to closing time, 30–50 road reports |
| Traffic | 0.30 | Typical level for the hour, or an active incident |

Low is below 30, moderate from 30, high from 55. An administrator can change all of these.

## Example

A ghat segment at night in fog: ghat 70, weather 60, traffic 20.

```
1 − (1 − 0.65×0.70)(1 − 0.70×0.60)(1 − 0.30×0.20) = 1 − 0.545 × 0.58 × 0.94 = 0.70   →  risk 70
```

A plain average of the five values would give 30 and hide the danger.

## Choosing a winner

- **Fastest:** least time.
- **Safest:** lowest risk. Routes within 3 points count as equal, and the quicker one wins. Otherwise a long, easy detour would win only by diluting the average.
- **Balanced:** half extra time in percent, half extra risk points.
- A route that is closed to your vehicle can never win.

## Wildlife trust

| Reporter | Starting confidence | Starting status |
| --- | --- | --- |
| Administrator (authorised source) | 95% | Verified |
| Verified reporter | 75% | Under review |
| Fleet operator | 60% | Under review |
| Vehicle contributor | 40% | Unverified |
| Traveller | 35% | Unverified |

Each other person who reports the same animal within 2.5 km and one hour adds 20 points. Reports below 60% appear on the map but send no alert.

All numbers on this page are assumptions chosen for the project.

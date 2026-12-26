"""Creates SYNTHETIC incidents. No real traffic measurements are used anywhere here."""
from pathlib import Path

import numpy as np
import pandas as pd

from ml.queue_model import HOURLY, INCIDENTS, LANE_CAPACITY, expected_clear_minutes, lognormal, recovery_minutes

OUT = Path(__file__).parent / "data" / "synthetic_incidents.csv"


def generate(rows: int = 12_000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    records = []
    for _ in range(rows):
        lanes = int(rng.choice([2, 4, 6], p=[0.5, 0.35, 0.15])) // 2  # lanes in one direction
        hour, weekend = float(rng.uniform(0, 24)), int(rng.random() < 2 / 7)
        capacity = LANE_CAPACITY * lanes
        demand = HOURLY[int(hour)] * rng.uniform(0.55, 1.0) * (0.85 if weekend else 1.0) * capacity * 0.92
        severity = int(rng.choice([1, 2, 3], p=[0.45, 0.38, 0.17]))
        blocked = int(min(lanes, max(1, round(severity / 3 * lanes))))
        rain = float(rng.choice([0, rng.exponential(4)], p=[0.7, 0.3]))
        open_share = max(0.12 if blocked == lanes else 0, (lanes - blocked) / lanes * 0.8)
        outflow = capacity * open_share * rng.uniform(0.8, 1.05)
        queue = max(0.0, demand - outflow) / 60 * rng.uniform(3, 35) / lanes * 7.5
        row = {
            "incident": str(rng.choice(INCIDENTS, p=[.28, .24, .2, .05, .08, .15])), "severity": severity,
            "lanes_total": lanes, "lanes_blocked": blocked, "queue_m": round(min(queue, 9000)),
            "inflow_vph": round(demand), "outflow_vph": round(outflow),
            "speed_kmh": round(max(3, 55 * min(1, outflow / max(demand, 1)) ** 1.5 * rng.uniform(0.7, 1.2)), 1),
            "hour": round(hour, 2), "is_weekend": weekend, "rain_mm": round(rain, 1),
        }
        # Nobody can know the real clearing time in advance, so it is random here.
        clear = lognormal(rng, expected_clear_minutes(row["incident"], severity, rain))
        row["recovery_min"] = recovery_minutes(row, clear)
        records.append(row)
    return pd.DataFrame(records)


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    data = generate()
    data.to_csv(OUT, index=False)
    print(f"{len(data)} synthetic rows written to {OUT}")

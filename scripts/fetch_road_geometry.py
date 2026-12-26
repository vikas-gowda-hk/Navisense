"""Downloads the REAL road shapes from OpenStreetMap (through an OSRM server).

    python scripts/fetch_road_geometry.py      takes about two minutes
    python -m database.seed_db                 loads the shapes and finds the bends again

The public OSRM server is a free demo service: this script asks once per second
and saves the answers, so it needs to run only once. Data © OpenStreetMap
contributors (ODbL).
"""
import json
import os
import sys
import time
from pathlib import Path

import httpx

SEED = Path(__file__).resolve().parents[1] / "database" / "seed"
OUT = SEED / "road_geometry_osm.json"
OSRM = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
PAUSE = float(os.environ.get("OSRM_PAUSE", "1.1"))


def main() -> int:
    network = json.loads((SEED / "network.json").read_text(encoding="utf-8"))
    places = {p[0]: (p[3], p[4]) for p in network["places"]}
    saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    skipped = []
    with httpx.Client(timeout=30, headers={"User-Agent": "Navisense student project"}) as client:
        for number, road in enumerate(network["roads"], 1):
            if road["id"] in saved:
                continue
            points = [places[road["a"]], *road.get("via", []), places[road["b"]]]
            # The guide points were placed by hand, so they are used only when they do not cause a detour.
            tries = [points, [points[0], points[-1]]] if len(points) > 2 else [points]
            best = None
            for attempt in tries:
                path = ";".join(f"{lon},{lat}" for lat, lon in attempt)
                try:
                    reply = client.get(f"{OSRM}/route/v1/driving/{path}", params={"overview": "full", "geometries": "geojson"})
                    reply.raise_for_status()
                    route = reply.json()["routes"][0]
                except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
                    print(f"  {road['id']}: {type(error).__name__}")
                    continue
                finally:
                    time.sleep(PAUSE)
                km = route["distance"] / 1000
                if best is None or abs(km - road["km"]) < abs(best[0] - road["km"]):
                    best = km, route["geometry"]["coordinates"]
            if best is None or not 0.6 <= best[0] / road["km"] <= 1.5:
                skipped.append(road["id"])  # probably a different road: keep the sample shape
                print(f"[{number}/{len(network['roads'])}] {road['id']}: kept the sample")
                continue
            saved[road["id"]] = {"km": round(best[0], 1), "coordinates": [[round(x, 5), round(y, 5)] for x, y in best[1]]}
            OUT.write_text(json.dumps(saved, separators=(",", ":")), encoding="utf-8")
            print(f"[{number}/{len(network['roads'])}] {road['id']}: {best[0]:.1f} km")
    print(f"\n{len(saved)} real shapes saved, {len(skipped)} roads keep their sample shape.")
    if not saved:
        print("The map server could not be reached. The app still works with sample shapes.")
        return 1
    print("Next: python -m database.seed_db")
    return 0


if __name__ == "__main__":
    sys.exit(main())

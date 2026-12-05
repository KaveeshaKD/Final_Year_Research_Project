"""Compare the company's recorded distances with real road distances (OSRM).

    python -m ml.calibrate_roads [--data data/trips.xlsx]

Saves artifacts/road_calibration.json: the median ratio dataset km / road km,
used to put road distances on the same scale the model was trained on.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from .features import dataset_place
from .places import ARTIFACTS, PLACES
from .routing import ROUTER_URL, _table


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ARTIFACTS.parent / "data" / "trips.xlsx"))
    df = pd.read_excel(ap.parse_args().data)
    keys = list(PLACES)
    dist = _table(tuple(dataset_place(k) for k in keys))
    if dist is None:
        raise SystemExit(f"Routing server {ROUTER_URL} not reachable")
    ix = {k: i for i, k in enumerate(keys)}
    road = []
    for p, d, q in zip(df["Pickup Location"], df["Destination Locations"], df["Drop off Location"]):
        stops = [p, *[s.strip() for s in d.split(";")], q]
        road.append(sum(dist[ix[a]][ix[b]] for a, b in zip(stops, stops[1:])))
    road = np.array(road)
    company = df["Total Distance km"].to_numpy(float)
    ratio = company / road
    factor = float(np.median(ratio))
    out = {
        "factor": round(factor, 4),
        "trips": int(len(df)),
        "router": ROUTER_URL,
        "mape_road_vs_company": round(float(np.mean(np.abs(road * factor - company) / company) * 100), 2),
        "ratio_p10_p90": [round(float(x), 3) for x in np.percentile(ratio, [10, 90])],
    }
    (ARTIFACTS / "road_calibration.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    main()

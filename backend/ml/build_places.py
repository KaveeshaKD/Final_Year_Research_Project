"""Build the searchable list of Sri Lankan towns and tourist sites.

    python -m ml.build_places path/to/LK.txt

LK.txt comes from GeoNames (https://download.geonames.org/export/dump/LK.zip,
CC BY 4.0). The 29 places from the company's trip dataset are kept with their
curated coordinates and listed first ("featured"); duplicate names get their
district added, e.g. "Ella (Badulla)".
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from .places import PLACES, region_of

OUT = Path(__file__).resolve().parent.parent / "data" / "places_lk.json"

# Populated places plus the kinds of sites tourists ask to be driven to.
KEEP = {
    "P": None,  # every populated place (city, town, village)
    "S": {"ANS", "RUIN", "TMPL", "MUS", "FT", "CSTL", "PAL", "MNMT", "AIRP", "RSTN", "PRT", "HTL", "RSRT", "ZOO", "GDN", "BDG"},
    "L": {"PRK", "RES", "RESN", "RESW"},
    "T": {"MT", "PK", "PLN", "RK", "CAPE", "PT", "ISL"},
    "H": {"BCH", "BAY", "FLLS", "LK", "RSV", "LGN"},
}
KIND = {"P": "Town", "S": "Site", "L": "Park", "T": "Nature", "H": "Water"}
CODE_KIND = {"AIRP": "Airport", "BCH": "Beach", "FLLS": "Waterfall", "PRK": "National park", "RESN": "Nature reserve",
             "RESW": "Wildlife reserve", "TMPL": "Temple", "ANS": "Ancient site", "RUIN": "Ruins", "FT": "Fort",
             "MUS": "Museum", "MT": "Mountain", "PK": "Peak", "RSV": "Reservoir", "LK": "Lake", "BAY": "Bay",
             "HTL": "Hotel", "RSRT": "Resort", "RSTN": "Railway station", "PLN": "Plain", "ZOO": "Zoo",
             "GDN": "Garden", "PPLC": "Capital", "PPLA": "District capital", "PPLA2": "Town"}


def main(src: str) -> None:
    rows = list(csv.reader(open(src, encoding="utf-8"), delimiter="\t"))
    # District (ADM2) names, keyed by (admin1, admin2) codes.
    districts = {(r[10], r[11]): r[1].replace(" District", "") for r in rows if r[7] == "ADM2"}
    provinces = {r[10]: r[1].replace(" Province", "") for r in rows if r[7] == "ADM1"}

    cands = []
    for r in rows:
        cls, code = r[6], r[7]
        if cls not in KEEP or (KEEP[cls] is not None and code not in KEEP[cls]):
            continue
        if cls == "P" and code in {"PPLH", "PPLQ", "PPLW"}:  # historical / abandoned / destroyed
            continue
        name = r[1].strip()
        if not name or len(name) < 3:
            continue
        lat, lng = float(r[4]), float(r[5])
        cands.append({
            "name": name,
            "lat": round(lat, 5), "lng": round(lng, 5),
            "district": districts.get((r[10], r[11])) or provinces.get(r[10], ""),
            "kind": CODE_KIND.get(code, KIND[cls]),
            "population": int(r[14] or 0),
            "rank": (2 if code in {"PPLC", "PPLA"} else 1 if cls == "P" and int(r[14] or 0) > 0 else 0),
        })

    # Featured: the dataset's places, with the coordinates the model was calibrated on.
    featured = [{"name": n, "lat": la, "lng": lo, "district": "", "kind": "Popular", "population": 0,
                 "rank": 9, "featured": True, "region": reg, "key": k}
                for k, (n, la, lo, reg) in PLACES.items()]
    taken = {f["name"].lower() for f in featured}
    near_featured = lambda c: any(abs(c["lat"] - f["lat"]) < .05 and abs(c["lng"] - f["lng"]) < .05
                                  for f in featured if f["name"].lower() == c["name"].lower())

    # Drop exact duplicates (same name within ~1 km), keeping the most important one.
    cands.sort(key=lambda c: (-c["rank"], -c["population"]))
    seen, unique = set(), []
    for c in cands:
        sig = (c["name"].lower(), round(c["lat"], 2), round(c["lng"], 2))
        if sig in seen or near_featured(c):
            continue
        seen.add(sig)
        unique.append(c)

    # Names must be unique: add the district (then the kind) to repeated names.
    counts = Counter(c["name"].lower() for c in unique)
    used = set(taken)
    for c in unique:
        name = c["name"]
        if counts[name.lower()] > 1 or name.lower() in taken:
            name = f"{c['name']} ({c['district'] or c['kind']})"
            if name.lower() in used:
                name = f"{c['name']} ({c['district']}, {c['kind']})"
            i = 2
            while name.lower() in used:
                name = f"{c['name']} ({c['district']} {i})"; i += 1
        used.add(name.lower())
        c["name"] = name
        c["featured"] = False
        c["region"] = region_of(c["lat"], c["lng"])

    allp = featured + unique
    OUT.write_text(json.dumps(allp, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(featured)} featured + {len(unique)} GeoNames places -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])

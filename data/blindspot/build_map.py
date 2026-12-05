"""Build the Karnataka TB blind-spot map data for the website (standard library only).

    python data/blindspot/build_map.py   ->  apps/web/lib/karnataka-blindspots.json

What a "blind spot" means here: a district that notifies fewer TB cases per person than the
state as a whole. Expected cases = the district's population x the state's notification rate,
so the ratio "notified / expected" is 1.0 for an average district. A low ratio can mean TB is
being missed (fewer tests, private doctors not notifying, long travel to a clinic), or simply
that there is less TB there. The map only says where to look first, not why.
This follows the idea in Pardeshi et al. (2021), who compared notification rates by area.

Inputs (git-ignored, in data/raw/blindspot/; see data/README.md for where they come from):
- district_2018_karnataka.csv: TB cases notified in 2018 per district, from India TB Report
  2019, Annexure 1.13, as extracted by Siddalingaiah H S, "Where to invest against TB in India"
  (github.com/hssling/india-tb-priority-tool, data licence CC BY 4.0).
- population_2011.csv: Census 2011 population per district (30 districts; Ballari includes
  today's Vijayanagara). The 30 add up exactly to the state total, 61,095,297.
- karnataka.topo.json: district outlines (Census 2011 boundaries), Guneet Narula,
  github.com/guneetnarula/indian-district-boundaries (MIT licence).

Caveats, also written into the output: 2018 cases are divided by 2011 population, which
grew unevenly between districts; and the data is old (2018) because newer district-wise
figures are not published in a form we could cite.
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "blindspot"
OUT = ROOT / "apps" / "web" / "lib" / "karnataka-blindspots.json"

# The TB report and the map spell some districts differently. Both are mapped to one name.
# The TB programme splits Bengaluru into "Bangalore City" (the city corporation) and
# "Bangalore Urban" (the rest); Census 2011 has one Bengaluru Urban district, so they're added.
TB_NAMES = {
    "Bagalkot": "Bagalkot",
    "Bangalore City": "Bengaluru Urban",
    "Bangalore Urban": "Bengaluru Urban",
    "Bangalore Rural": "Bengaluru Rural",
    "Belgaum": "Belagavi",
    "Bellary": "Ballari",
    "Bidar": "Bidar",
    "Bijapur": "Vijayapura",
    "Chamarajanagar": "Chamarajanagar",
    "Chikkaballapur": "Chikkaballapur",
    "Chikmagalur": "Chikkamagaluru",
    "Chitradurga": "Chitradurga",
    "Dakshina Kannada": "Dakshina Kannada",
    "Davanagere": "Davanagere",
    "Dharwad": "Dharwad",
    "Gadag": "Gadag",
    "Gulbarga": "Kalaburagi",
    "Hassan": "Hassan",
    "Haveri": "Haveri",
    "Kodagu": "Kodagu",
    "Kolar": "Kolar",
    "Koppal": "Koppal",
    "Mandya": "Mandya",
    "Mysore": "Mysuru",
    "Raichur": "Raichur",
    "Ramanagara": "Ramanagara",
    "Shimoga": "Shivamogga",
    "Tumkur": "Tumakuru",
    "Udupi": "Udupi",
    "Uttara Kannada": "Uttara Kannada",
    "Yadgiri": "Yadgir",
}
MAP_NAMES = {
    "Bagalkote": "Bagalkot",
    "Bengaluru": "Bengaluru Urban",
    "Chamarajanagara": "Chamarajanagar",
    "Chikkaballapura": "Chikkaballapur",
    "Mysuru": "Mysuru",
}

WIDTH = 600  # SVG units; the height follows from the map's shape
BLIND_SPOT_RATIO = 0.75  # below 75% of the state's rate counts as a possible blind spot


def read_notifications() -> dict[str, dict[str, int]]:
    totals: dict[str, dict[str, int]] = {}
    with open(RAW / "district_2018_karnataka.csv") as f:
        for row in csv.DictReader(f):
            name = TB_NAMES[row["district"]]
            entry = totals.setdefault(name, {"notified": 0, "private": 0})
            entry["notified"] += int(row["notified"])
            entry["private"] += int(row["notified_private"])
    return totals


def read_population() -> dict[str, int]:
    with open(RAW / "population_2011.csv") as f:
        return {row["district"]: int(row["population_2011"]) for row in csv.DictReader(f)}


def district_paths() -> tuple[dict[str, str], float]:
    """Turn the TopoJSON outlines into SVG path strings, one per district.

    TopoJSON stores shared borders ("arcs") once, as small integer steps; each district
    lists the arcs around it (a negative number means "walk that arc backwards").
    """
    topo = json.loads((RAW / "karnataka.topo.json").read_text())
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            points.append((x * sx + tx, y * sy + ty))  # longitude, latitude
        arcs.append(points)

    geometries = next(iter(topo["objects"].values()))["geometries"]
    all_points = [p for arc in arcs for p in arc]
    min_lon, max_lon = min(p[0] for p in all_points), max(p[0] for p in all_points)
    min_lat, max_lat = min(p[1] for p in all_points), max(p[1] for p in all_points)
    # Squash longitude by cos(latitude) so the state isn't stretched sideways.
    squash = math.cos(math.radians((min_lat + max_lat) / 2))
    scale = WIDTH / ((max_lon - min_lon) * squash)
    height = (max_lat - min_lat) * scale

    def xy(lon: float, lat: float) -> str:
        return f"{(lon - min_lon) * squash * scale:.1f},{(max_lat - lat) * scale:.1f}"

    def ring(indexes: list[int]) -> str:
        points = []
        for i in indexes:
            arc = arcs[i] if i >= 0 else arcs[~i][::-1]
            points.extend(arc if not points else arc[1:])
        return "M" + "L".join(xy(*p) for p in points) + "Z"

    paths = {}
    for g in geometries:
        polygons = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
        d = "".join(ring(r) for polygon in polygons for r in polygon)
        name = g["properties"]["district"]
        paths[MAP_NAMES.get(name, name)] = d
    return paths, round(height, 1)


def main() -> None:
    notified, population, (paths, height) = read_notifications(), read_population(), district_paths()
    assert set(notified) == set(population) == set(paths), "district names don't line up"
    state_rate = sum(n["notified"] for n in notified.values()) / sum(population.values())
    districts = []
    for name in sorted(paths):
        cases, people = notified[name]["notified"], population[name]
        expected = people * state_rate
        districts.append(
            {
                "district": name,
                "path": paths[name],
                "notified_2018": cases,
                "population_2011": people,
                "rate_per_100k": round(cases / people * 100_000, 1),
                "expected": round(expected),
                "ratio": round(cases / expected, 2),
                "private_share": round(notified[name]["private"] / cases, 3),
                "blind_spot": cases / expected < BLIND_SPOT_RATIO,
            }
        )
    out = {
        "width": WIDTH,
        "height": height,
        "state_rate_per_100k": round(state_rate * 100_000, 1),
        "blind_spot_ratio": BLIND_SPOT_RATIO,
        "caveats": [
            "TB cases notified in 2018 divided by 2011 Census population: populations grew "
            "unevenly, so treat small differences as noise.",
            "A low ratio can mean missed TB or simply less TB. It shows where to look first.",
        ],
        "sources": [
            "Notifications: India TB Report 2019, Annexure 1.13 (Central TB Division, MoHFW), "
            "extracted by Siddalingaiah H S, github.com/hssling/india-tb-priority-tool (CC BY 4.0)",
            "Population: Census of India 2011",
            "District outlines: Guneet Narula, github.com/guneetnarula/indian-district-boundaries (MIT)",
        ],
        "districts": districts,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(districts)} districts, state rate {out['state_rate_per_100k']}/100k -> {OUT}")
    for d in sorted(districts, key=lambda d: d["ratio"]):
        print(f"  {d['district']:18} {d['rate_per_100k']:6} /100k  ratio {d['ratio']}")


if __name__ == "__main__":
    main()

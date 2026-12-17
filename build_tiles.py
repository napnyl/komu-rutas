#!/usr/bin/env python3
"""Komu map packs: OpenStreetMap extracts → static 0.5° cells for the apps.

The apps download the tiles around the user once (only when the user asks)
and then work with no connection. Each tile uses the same compact format as
the bundled Quito map (scripts/map/build_quito_map.py), plus a `places` list
the app uses to name the downloaded area.

Steps (run monthly on GitHub by github/mapas.yml; azure-pipelines-maps.yml signs and uploads):

    # 1. One region (a Geofabrik extract) → partial tiles under work/<region>/
    python3 scripts/map/packs/build_tiles.py extract ecuador-latest.osm.pbf work/ecuador

    # 2. All regions → publishable cells (gzip) + manifest; drops tiles in China
    python3 scripts/map/packs/build_tiles.py finalize out/ work/* --exclude china.poly

Regions are cut into 0.1° tiles (so features are clipped finely), and the
published files group 5 × 5 tiles into one 0.5° cell (~55 km): far fewer files
to upload by FTP (Ecuador: 103 instead of 1 336) and at most ~550 KB per cell
in the densest cities. The apps download the 1–4 cells around the user and
keep only what falls in their ~22 km area.

Output layout (static gzip files; the apps unzip them, no server setup needed):

    out/v2/manifest.json
    out/v2/<latIndex>/<lngIndex>.json     latIndex = floor(lat * 2), lngIndex = floor(lng * 2)

Needs osmium-tool (`brew install osmium-tool` / `apt-get install osmium-tool`)
and Python 3.9+ (standard library only). Data © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse, gzip, hashlib, json, math, os, subprocess, sys, tempfile, time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nombres import app_id, names  # noqa: E402
from poligonos import inside, read_poly  # noqa: E402

TILE = 0.1               # degrees per tile side (clipping grid)
CELL_TILES = 5           # tiles per published cell side → 0.5° cells
CELL = TILE * CELL_TILES
TOLERANCE = 0.00004      # ~4.5 m Douglas-Peucker, same as the apps
MAX_FILE_BYTES = 25_000_000   # unzipped; same limit as the apps (MAX_TILE_BYTES)
ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"
ROAD_CLASS = {"motorway": 0, "trunk": 0, "motorway_link": 0, "trunk_link": 0,
              "primary": 1, "primary_link": 1, "secondary": 2, "secondary_link": 2, "tertiary": 3,
              "residential": 4, "unclassified": 4, "living_street": 4}
# Area names drawn on the map: rank 0 city … 3 neighbourhood (smaller ranks show from farther away).
AREA_RANK = {"city": 0, "town": 1, "suburb": 2, "village": 2, "quarter": 3, "neighbourhood": 3, "hamlet": 3}
POI_KIND = {"hospital": "hospital", "clinic": "clinic", "fire_station": "fire", "police": "police"}
FILTERS = [
    "w/highway=" + ",".join(ROAD_CLASS),
    "wr/leisure=park",
    "nwr/amenity=hospital,clinic,fire_station,police",
    "nwr/emergency=assembly_point",
    "nwr/place=" + ",".join(AREA_RANK),
]


# --- geometry helpers (mirrors KomuOverpass in both apps) --------------------

def simplify(points, tol=TOLERANCE):
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (ay, ax), (by, bx) = points[a], points[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best, idx = 0.0, -1
        for i in range(a + 1, b):
            py, px = points[i]
            d = math.hypot(px - ax, py - ay) if norm == 0 else abs(dy * px - dx * py + bx * ay - by * ax) / norm
            if d > best:
                best, idx = d, i
        if best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(points, keep) if k]


def encode(points):
    """1e-5° integers, first point absolute then deltas."""
    out, prev = [], (0, 0)
    for i, (lat, lng) in enumerate(points):
        q = (round(lat * 1e5), round(lng * 1e5))
        if i and q == prev:
            continue
        out += [q[0] - prev[0], q[1] - prev[1]] if out else [q[0], q[1]]
        prev = q
    return out


def tile_of(lat, lng):
    return math.floor(lat / TILE + 1e-9), math.floor(lng / TILE + 1e-9)


def tiles_of_box(s, w, n, e):
    (ts, tw), (tn, te) = tile_of(s, w), tile_of(n, e)
    return [(y, x) for y in range(ts, tn + 1) for x in range(tw, te + 1)]


def clip_line(points):
    """Splits a line into one or more pieces per tile; pieces share edge points."""
    pieces = defaultdict(list)            # tile -> list of runs of segment indices
    for i in range(len(points) - 1):
        (a_lat, a_lng), (b_lat, b_lng) = points[i], points[i + 1]
        for t in tiles_of_box(min(a_lat, b_lat), min(a_lng, b_lng), max(a_lat, b_lat), max(a_lng, b_lng)):
            runs = pieces[t]
            if runs and runs[-1][1] == i:
                runs[-1][1] = i + 1
            else:
                runs.append([i, i + 1])
    return {t: [points[a:b + 1] for a, b in runs] for t, runs in pieces.items()}


def centroid(ring):
    return sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)


# --- step 1: extract one region ---------------------------------------------

def read_features(pbf):
    """Yields GeoJSON features for the objects Komu draws (via osmium-tool)."""
    with tempfile.TemporaryDirectory() as tmp:
        filtered = os.path.join(tmp, "komu.osm.pbf")
        subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", filtered, pbf, *FILTERS], check=True)
        export = subprocess.Popen(
            ["osmium", "export", "-f", "geojsonseq", "-x", "print_record_separator=false",
             "-i", "sparse_file_array," + os.path.join(tmp, "locations"),
             "--geometry-types=point,linestring,polygon", filtered],
            stdout=subprocess.PIPE, text=True, encoding="utf-8")
        for line in export.stdout:
            line = line.strip().lstrip("\x1e")
            if line:
                yield json.loads(line)
        if export.wait() != 0:
            raise SystemExit("osmium export failed")


def latlng(coords):
    return [(c[1], c[0]) for c in coords]


def outer_rings(geometry):
    if geometry["type"] == "Polygon":
        return [latlng(geometry["coordinates"][0])]
    if geometry["type"] == "MultiPolygon":
        return [latlng(poly[0]) for poly in geometry["coordinates"]]
    return []


def compact(item):
    return json.dumps(item, ensure_ascii=False, separators=(",", ":"))


def extract(pbf, outdir):
    # Every feature is kept as its JSON text: Germany or France do not fit in memory as lists.
    tiles = defaultdict(lambda: {"roads": [], "parks": [], "pois": [], "places": [], "areas": []})
    counts = defaultdict(int)
    for f in read_features(pbf):
        tags, g = f.get("properties") or {}, f.get("geometry") or {}
        name = tags.get("name", "")
        kind = g.get("type")
        if tags.get("highway") in ROAD_CLASS and kind == "LineString":
            line = simplify(latlng(g["coordinates"]))
            for t, parts in clip_line(line).items():
                for part in parts:
                    if len(part) > 1:
                        tiles[t]["roads"].append(compact([ROAD_CLASS[tags["highway"]], name, encode(part)]))
                        counts["roads"] += 1
        elif tags.get("leisure") == "park" and kind in ("Polygon", "MultiPolygon"):
            for ring in outer_rings(g):
                ring = simplify(ring)
                if len(ring) < 3:
                    continue
                lats, lngs = [p[0] for p in ring], [p[1] for p in ring]
                for t in tiles_of_box(min(lats), min(lngs), max(lats), max(lngs)):
                    tiles[t]["parks"].append(compact([name, encode(ring)]))
                counts["parks"] += 1
        poi = POI_KIND.get(tags.get("amenity")) or ("assembly" if tags.get("emergency") == "assembly_point" else None)
        if poi and (name or poi in ("hospital", "fire", "assembly")):
            if kind == "Point":
                lat, lng = g["coordinates"][1], g["coordinates"][0]
            elif kind in ("Polygon", "MultiPolygon"):
                lat, lng = centroid(outer_rings(g)[0])
            elif kind == "LineString" and g["coordinates"][0] != g["coordinates"][-1]:
                lat, lng = centroid(latlng(g["coordinates"]))   # closed ways also come as polygons
            else:
                continue
            tiles[tile_of(lat, lng)]["pois"].append(compact([poi, name, round(lat * 1e5), round(lng * 1e5)]))
            counts["pois"] += 1
        if tags.get("place") in AREA_RANK and name:
            if kind == "Point":
                lat, lng = g["coordinates"][1], g["coordinates"][0]
            elif kind in ("Polygon", "MultiPolygon"):
                lat, lng = centroid(outer_rings(g)[0])
            else:
                lat = None
            if lat is not None:
                tiles[tile_of(lat, lng)]["areas"].append(compact([name, round(lat * 1e5), round(lng * 1e5), AREA_RANK[tags["place"]]]))
                counts["areas"] += 1
        if tags.get("place") in ("city", "town") and name and kind == "Point":
            lat, lng = g["coordinates"][1], g["coordinates"][0]
            tiles[tile_of(lat, lng)]["places"].append(compact([name, round(lat * 1e5), round(lng * 1e5), tags["place"] == "city"]))
    os.makedirs(outdir, exist_ok=True)
    for (y, x), data in tiles.items():
        with open(os.path.join(outdir, f"{y}_{x}.json"), "w", encoding="utf-8") as fh:
            fh.write("{" + ",".join(f'"{k}":[{",".join(v)}]' for k, v in data.items()) + "}")
    print(f"{os.path.basename(pbf)}: tiles={len(tiles)} " + " ".join(f"{k}={v}" for k, v in sorted(counts.items())))


# --- step 2: merge regions, drop excluded areas, publish ---------------------

def _digest_of_file(path):
    try:
        with open(path, "rb") as fh:
            cell = json.loads(gzip.decompress(fh.read()))
    except (OSError, ValueError):
        return None
    cell.pop("v", None)
    cell.pop("updated", None)
    return hashlib.sha256(json.dumps(cell, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def check_size(name, raw):
    if len(raw) > MAX_FILE_BYTES:
        raise SystemExit(f"{name}: {len(raw)} bytes; the apps refuse more than {MAX_FILE_BYTES}")


def finalize(outdir, workdirs, exclude):
    excluded = [ring for path in exclude for ring in read_poly(path)]
    by_cell = defaultdict(list)                      # cell -> partial tile files
    skipped = 0
    for d in workdirs:
        for fn in os.listdir(d):
            if not fn.endswith(".json"):
                continue
            y, x = map(int, fn[:-5].split("_"))
            if excluded and inside((y + 0.5) * TILE, (x + 0.5) * TILE, excluded):
                skipped += 1
                continue
            by_cell[(y // CELL_TILES, x // CELL_TILES)].append(os.path.join(d, fn))
    now = int(time.time())
    # Cells whose content did not change keep their file (and date), so the
    # FTP upload (lftp mirror --only-newer) sends only what is new.
    hashes_path = os.path.join(outdir, "v2", ".hashes.json")
    try:
        with open(hashes_path) as fh:
            old_hashes = json.load(fh)
    except (OSError, ValueError):
        old_hashes = {}
    new_hashes = {}
    written = unchanged = total_bytes = 0
    for (cy, cx), paths in sorted(by_cell.items()):
        merged = {"roads": [], "parks": [], "pois": [], "places": [], "areas": []}
        seen = set()
        for p in paths:
            with open(p, encoding="utf-8") as fh:
                part = json.load(fh)
            for k in merged:
                for item in part.get(k, []):
                    sig = (k, json.dumps(item, ensure_ascii=False))
                    if sig not in seen:              # same feature from two regions / tiles
                        seen.add(sig)
                        merged[k].append(item)
        if not merged["roads"] and not merged["pois"] and not merged["parks"]:
            continue
        merged["roads"].sort(key=lambda r: -r[0])     # minor roads drawn first
        s, w = round(cy * CELL * 1e5), round(cx * CELL * 1e5)
        body = {"attribution": ATTRIBUTION,
                "bbox": [s, w, s + round(CELL * 1e5), w + round(CELL * 1e5)], **merged}
        key = f"{cy}/{cx}"
        digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        dest = os.path.join(outdir, "v2", str(cy), f"{cx}.json")
        new_hashes[key] = digest
        if key not in old_hashes and os.path.exists(dest):
            old_hashes[key] = _digest_of_file(dest)           # first run after an older build
        if old_hashes.get(key) == digest and os.path.exists(dest):
            unchanged += 1
        else:
            cell = {"v": 1, "updated": now, **body}
            raw = json.dumps(cell, ensure_ascii=False, separators=(",", ":")).encode()
            check_size(key, raw)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(gzip.compress(raw, 9, mtime=0))
            written += 1
        total_bytes += os.path.getsize(dest)
    write_indexes(outdir, workdirs, excluded, set(new_hashes))
    manifest = {"v": 2, "updated": now, "cell": CELL, "attribution": ATTRIBUTION, "cells": len(new_hashes)}
    os.makedirs(os.path.join(outdir, "v2"), exist_ok=True)
    with open(os.path.join(outdir, "v2", "manifest.json"), "w") as fh:
        json.dump(manifest, fh)
    with open(hashes_path, "w") as fh:
        json.dump(new_hashes, fh)
    print(f"cells={len(new_hashes)} new_or_changed={written} unchanged={unchanged} "
          f"excluded_tiles={skipped} gzip_bytes={total_bytes}")


def write_indexes(outdir, workdirs, excluded, published):
    """v2/paises.json (countries: name, bbox, cells, size) and v2/ciudades.json
    (cities and towns: name, position, country) for the apps' download menu."""
    countries, places, seen = [], [], set()
    for d in sorted(workdirs):
        cid = app_id(os.path.basename(os.path.normpath(d)))
        cells, box = set(), None
        for fn in os.listdir(d):
            if not fn.endswith(".json"):
                continue
            y, x = map(int, fn[:-5].split("_"))
            if excluded and inside((y + 0.5) * TILE, (x + 0.5) * TILE, excluded):
                continue
            cell = (y // CELL_TILES, x // CELL_TILES)
            if f"{cell[0]}/{cell[1]}" not in published:
                continue
            cells.add(cell)
            box = [min(box[0], y), min(box[1], x), max(box[2], y + 1), max(box[3], x + 1)] if box else [y, x, y + 1, x + 1]
            with open(os.path.join(d, fn), encoding="utf-8") as fh:
                for name, lat, lng, is_city in json.load(fh).get("places", []):
                    if (name, lat, lng) not in seen:
                        seen.add((name, lat, lng))
                        places.append([name, lat, lng, cid, bool(is_city)])
        if not cells:
            continue
        size = sum(os.path.getsize(os.path.join(outdir, "v2", str(cy), f"{cx}.json")) for cy, cx in cells)
        es, en = names(cid)
        countries.append({"id": cid, "es": es, "en": en, "bytes": size,
                          "bbox": [round(v * TILE * 1e5) for v in box], "cells": sorted(cells)})
    countries.sort(key=lambda c: c["es"])
    places.sort(key=lambda p: (not p[4], p[0]))           # cities first, then towns
    for name, data in (("paises.json", {"v": 1, "countries": countries}), ("ciudades.json", {"v": 1, "places": places})):
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        check_size(name, raw)
        with open(os.path.join(outdir, "v2", name), "wb") as fh:      # gzip, like the cells
            fh.write(gzip.compress(raw, 9, mtime=0))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("pbf")
    e.add_argument("outdir")
    f = sub.add_parser("finalize")
    f.add_argument("outdir")
    f.add_argument("workdirs", nargs="+")
    f.add_argument("--exclude", action="append", default=[], help=".poly area to leave out (repeatable)")
    a = ap.parse_args()
    if a.cmd == "extract":
        extract(a.pbf, a.outdir)
    else:
        finalize(a.outdir, a.workdirs, a.exclude)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Lists the Geofabrik extracts Komu builds its maps and routes from (the whole world except China).

    python3 regions.py index-v1-nogeom.json                 # all regions
    python3 regions.py index-v1-nogeom.json --batch 3 --of 12
    python3 regions.py index-v1-nogeom.json --wave 1        # one rollout wave

Waves: 1 and 2 = the countries the apps offer first; 3 = the United States, Japan, Turkey,
Brazil and the rest of the Americas; 4 = everyone else (except China).

Prints "<id> <pbf url>" per line. Countries are used whole (each is processed in
minutes); the United States is split into states.
"""
import argparse, json

EXCLUDED = {"china",           # Komu is not offered in China
            "ile-de-clipperton"}  # nobody lives there and it has no streets: nothing to build
# Geofabrik groups that duplicate their member countries
SKIP = {"sea", "alps", "dach", "britain-and-ireland", "great-britain", "south-africa-and-lesotho"}
# Too big for one hosted job (cut off at 60 min): use their children instead
# (US states, India's zones, Indonesia's islands). A child keeps its parent as "group",
# so a wave that names the parent includes all of its children.
SPLIT = {"us", "india", "indonesia"}

WAVES = {
    1: "ecuador colombia peru mexico chile guatemala honduras el-salvador nicaragua costa-rica panama "
       "cuba haiti-and-domrep jamaica us/puerto-rico venezuela bolivia paraguay uruguay argentina spain",
    2: "philippines indonesia nepal bangladesh myanmar pakistan india iran madagascar uganda kenya "
       "ethiopia nigeria",
    3: "japan turkey brazil canada belize guyana suriname bahamas",   # + every US state (below)
}


def regions(index):
    features = [f["properties"] for f in index["features"]]
    children = {}
    for p in features:
        children.setdefault(p.get("parent"), []).append(p)
    out = []
    for top in children.get(None, []):
        kids = children.get(top["id"], [])
        if not kids:
            out.append(top)                           # e.g. russia, antarctica
            continue
        for p in kids:
            if p["id"] in EXCLUDED | SKIP:
                continue
            if p["id"] in SPLIT:
                out += [dict(c, group=p["id"]) for c in children.get(p["id"], [])
                        if not c["id"].startswith(p["id"] + "-")]
            else:
                out.append(p)
    return sorted(out, key=lambda p: p["id"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("index")
    ap.add_argument("--batch", type=int, default=0, help="1-based batch number")
    ap.add_argument("--of", type=int, default=1, help="number of batches")
    ap.add_argument("--wave", type=int, action="append", default=[],
                    help="rollout wave (1-4; repeatable); 4 = everything else")
    a = ap.parse_args()
    with open(a.index) as fh:
        all_regions = regions(json.load(fh))
    if a.wave:
        chosen = {w: set(WAVES[w].split()) for w in WAVES}
        chosen[3] |= {p["id"] for p in all_regions if p["id"].startswith("us/") and p["id"] != "us/puerto-rico"}
        earlier = set().union(*chosen.values())
        wanted = set(a.wave)
        def keys(p):
            return {p["id"], p.get("group")} - {None}
        all_regions = [p for p in all_regions
                       if any((keys(p) & chosen[w]) if w in chosen else not (keys(p) & earlier) for w in wanted)]
    for i, p in enumerate(all_regions):
        if a.batch == 0 or i % a.of == a.batch - 1:
            print(p["id"], p["urls"]["pbf"])


if __name__ == "__main__":
    main()

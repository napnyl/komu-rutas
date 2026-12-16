"""Geofabrik .poly files: which places are inside an area."""


def read_poly(path):
    """Geofabrik .poly → list of outer rings [(lat, lng), ...] (holes ignored)."""
    with open(path) as fh:
        lines = [l.strip() for l in fh if l.strip()][1:]
    rings, i = [], 0
    while i < len(lines) and lines[i] != "END":
        hole, ring = lines[i].startswith("!"), []
        i += 1
        while lines[i] != "END":
            lng, lat = map(float, lines[i].split()[:2])
            ring.append((lat, lng))
            i += 1
        i += 1
        if not hole:
            rings.append(ring)
    return rings


def inside(lat, lng, rings):
    hit = False
    for ring in rings:
        j = len(ring) - 1
        for i in range(len(ring)):
            (yi, xi), (yj, xj) = ring[i], ring[j]
            if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
    return hit

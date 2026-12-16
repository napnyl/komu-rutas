#!/usr/bin/env python3
"""Komu route packs: OpenStreetMap extracts → Valhalla street graphs for "Cómo llegar".

Every map the user downloads brings the streets the phone needs to compute routes
by car and on foot with no connection (engine: Valhalla, MIT, inside both apps).

    # 1. One region (Geofabrik extract) → out/<id>-<build>/
    python3 build_routes.py build ecuador-latest.osm.pbf out --id ecuador --exclude china.poly
    # 2. The streets of Quito that ship inside the apps
    python3 build_routes.py bundle out/ecuador-<build> quito.bin --bbox=-0.40,-78.60,0.02,-78.33

A published region is one folder (one GitHub release) with:

    indice.json     {"v": 2, "id", "build", "bbox", "parts": [tiles in each file], "tiles": [[level, tile, bytes, sha256]]}
    calles-0.bin    the .krt files one after another, in the order of the index; a region over
                    1.9 GB goes on in calles-1.bin… A .krt is never split between two files.

The apps read only the bytes they need (HTTP Range). The signed list of regions fixes the
SHA-256 of every index, and each index fixes the hash of every tile, so a changed file is
refused wherever it is hosted. Tiles of one region only fit tiles of the same build.

A region is a graph of its own: a trip must fit in one region.

.krt = gzip of: b"KRT1", u8 number of sections, then per section u32 length, u8 stride and,
when stride > 1, one flag byte per column (1 = each byte is the difference with the row
above), then all the bytes. Sections with a stride are stored column by column: the
same Valhalla tile takes ~30 % less than with plain gzip. Little endian.

Needs osmium-tool, perl and `pip install pyvalhalla==3.9.3`. Data © OpenStreetMap contributors, ODbL 1.0.
"""
import argparse, glob, gzip, hashlib, json, math, os, shutil, struct, subprocess, sys, tempfile, time, zlib
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from poligonos import inside, read_poly  # noqa: E402

TILE_DEGREES = {0: 4.0, 1: 1.0, 2: 0.25}
FILTERS = ["w/highway", "w/route=ferry,shuttle_train", "r/type=restriction,connectivity", "r/type=restriction:*"]
# Coordinates to 1e-5° (~1 m): much smaller shapes, no visible difference on a phone.
ROUND = r'if(/^n/){s/ ([xy])(-?\d+\.\d+)/" $1".sprintf("%.5f",$2)/ge}'
MAX_TILE_BYTES = 160_000_000     # the apps refuse anything bigger once unzipped
MAX_PART_BYTES = 1_900_000_000   # GitHub: every file of a release must be under 2 GiB


# --- the .krt format ----------------------------------------------------------

def _columns(data, stride):
    rows = len(data) // stride * stride
    flags, out = bytearray(), []
    for i in range(stride):
        plain = data[i:rows:stride]
        delta = bytes((b - a) & 255 for a, b in zip(b"\0" + plain, plain))
        use = len(zlib.compress(delta, 1)) < len(zlib.compress(plain, 1))
        flags.append(use)
        out.append(delta if use else plain)
    return bytes(flags), b"".join(out) + data[rows:]


def sections(tile):
    """(start, end, stride) of the fixed-size records of a Valhalla 3 tile (graphtileheader.h)."""
    counts, = struct.unpack_from("<Q", tile, 40)
    nodes, edges = counts & (2**21 - 1), (counts >> 21) & (2**21 - 1)
    transitions = struct.unpack_from("<I", tile, 48)[0] & (2**22 - 1)
    restrictions, = struct.unpack_from("<I", tile, 96)
    bins, = struct.unpack_from("<I", tile, 40 + 43 * 4)
    a = 272
    b = a + nodes * 32
    c = b + transitions * 8
    d = c + edges * 48
    e = restrictions - bins * 8
    if not a <= b <= c <= d <= e <= restrictions <= len(tile):
        return [(0, len(tile), 1)]                      # not the layout we know: store it as it is
    return [(0, a, 1), (a, b, 32), (b, c, 8), (c, d, 48), (d, e, 1), (e, restrictions, 8), (restrictions, len(tile), 1)]


def encode(tile):
    head, body = [], []
    for start, end, stride in sections(tile):
        if end == start:
            continue
        part = tile[start:end]
        if stride == 1:
            head.append(struct.pack("<IB", len(part), 1))
        else:
            flags, part = _columns(part, stride)
            head.append(struct.pack("<IB", len(part), stride) + flags)
        body.append(part)
    return gzip.compress(b"KRT1" + bytes([len(head)]) + b"".join(head) + b"".join(body), 9, mtime=0)


def decode(krt):
    raw = gzip.decompress(krt)
    if raw[:4] != b"KRT1":
        raise ValueError("not a .krt file")
    pos, parts = 5, []
    for _ in range(raw[4]):
        length, stride = struct.unpack_from("<IB", raw, pos)
        pos += 5
        flags = raw[pos:pos + stride] if stride > 1 else b""
        pos += len(flags)
        parts.append((length, stride, flags))
    out = bytearray()
    for length, stride, flags in parts:
        data = raw[pos:pos + length]
        pos += length
        if stride == 1:
            out += data
            continue
        rows, cols = length // stride, bytearray(length)
        for i in range(stride):
            prev = 0
            for r in range(rows):
                v = data[i * rows + r]
                if flags[i]:
                    v = prev = (v + prev) & 255
                cols[r * stride + i] = v
        cols[rows * stride:] = data[rows * stride:]
        out += cols
    return bytes(out)


# --- build --------------------------------------------------------------------

def tile_box(level, tile):
    size = TILE_DEGREES[level]
    row, col = divmod(tile, round(360 / size))
    return row * size - 90, col * size - 180, size       # south, west, side


def tool(name):
    # pyvalhalla's launchers look themselves up in PATH.
    here = os.path.dirname(os.path.abspath(sys.executable))
    if here not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = here + os.pathsep + os.environ.get("PATH", "")
    if not shutil.which(name):
        raise SystemExit(f"Falta {name}: pip install pyvalhalla==3.9.3")
    return name


def _publish(job):
    src, level, tile, dest = job
    with open(src, "rb") as fh:
        raw = fh.read()
    if len(raw) > MAX_TILE_BYTES:
        raise SystemExit(f"tile {level}/{tile} is too big ({len(raw)} bytes)")
    krt = encode(raw)
    with open(dest, "wb") as fh:
        fh.write(krt)
    return [level, tile, len(krt), hashlib.sha256(krt).hexdigest()]


def build(pbf, out, rid, exclude, jobs):
    excluded = [ring for path in exclude for ring in read_poly(path)]
    with tempfile.TemporaryDirectory(dir=os.environ.get("KOMU_RUTAS_TMP")) as tmp:
        run = lambda *a, **k: subprocess.run(a, check=True, **k)
        conf, tiles, admins = (os.path.join(tmp, n) for n in ("valhalla.json", "tiles", "admins.sqlite"))
        with open(conf, "w") as fh:
            run(tool("valhalla_build_config"), "--mjolnir-tile-dir", tiles, "--mjolnir-admin", admins,
                "--mjolnir-timezone", "", "--mjolnir-concurrency", str(jobs), stdout=fh)
        with open(conf) as fh:
            cfg = json.load(fh)
        cfg["mjolnir"]["data_processing"]["build_bounding_circles"] = False
        with open(conf, "w") as fh:
            json.dump(cfg, fh)

        def step(*args):
            done = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            if done.returncode:
                raise SystemExit(f"{args[0]} failed:\n{done.stdout[-3000:]}")

        # Country borders say on which side people drive; they come from the whole extract.
        step(tool("valhalla_build_admins"), "-c", conf, os.path.abspath(pbf))
        streets, rounded = os.path.join(tmp, "s.osm.pbf"), os.path.join(tmp, "r.osm.pbf")
        run("osmium", "tags-filter", "--no-progress", "-o", streets, pbf, *FILTERS)
        cat = subprocess.Popen(["osmium", "cat", streets, "-f", "opl,add_metadata=false"], stdout=subprocess.PIPE)
        perl = subprocess.Popen(["perl", "-pe", ROUND], stdin=cat.stdout, stdout=subprocess.PIPE)
        run("osmium", "cat", "-F", "opl", "-", "-o", rounded, stdin=perl.stdout)
        if cat.wait() or perl.wait():
            raise SystemExit("osmium cat failed")
        step(tool("valhalla_build_tiles"), "-c", conf, rounded)
        build_id = time.strftime("%Y%m%d", time.gmtime())
        loose = os.path.join(tmp, "krt")
        work, box, skipped = [], None, 0
        for path in sorted(glob.glob(os.path.join(tiles, "**", "*.gph"), recursive=True)):
            parts = os.path.relpath(path, tiles)[:-4].split(os.sep)
            level, tile = int(parts[0]), int("".join(parts[1:]))
            if level not in TILE_DEGREES:
                continue
            s, w, side = tile_box(level, tile)
            if level == 2:
                if excluded and inside(s + side / 2, w + side / 2, excluded):
                    skipped += 1
                    continue
                box = [min(box[0], s), min(box[1], w), max(box[2], s + side), max(box[3], w + side)] if box else [s, w, s + side, w + side]
            os.makedirs(os.path.join(loose, str(level)), exist_ok=True)
            work.append((path, level, tile, os.path.join(loose, str(level), f"{tile}.krt")))
        if box is None:
            print(f"{rid}: no streets")
            return None
        with ProcessPoolExecutor(jobs) as pool:
            listed = list(pool.map(_publish, work))
        dest = os.path.join(out, f"{rid}-{build_id}")
        pack(dest, rid, build_id, [round(v * 1e5) for v in box], listed,
             lambda level, tile: os.path.join(loose, str(level), f"{tile}.krt"))
    size = sum(t[2] for t in listed)
    print(f"{rid}: tiles={len(listed)} bytes={size} excluded={skipped}")
    return dest


def pack(dest, rid, build_id, bbox, tiles, source, limit=MAX_PART_BYTES):
    """Joins the .krt files and writes the index."""
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    tiles, parts, size, out = sorted(tiles), [], 0, None
    for level, tile, length, _ in tiles:
        if out is None or size + length > limit:
            if out:
                out.close()
            out, size = open(os.path.join(dest, f"calles-{len(parts)}.bin"), "wb"), 0
            parts.append(0)
        with open(source(level, tile), "rb") as fh:
            shutil.copyfileobj(fh, out)
        parts[-1] += 1
        size += length
    out.close()
    with open(os.path.join(dest, "indice.json"), "w") as fh:
        json.dump({"v": 2, "id": rid, "build": build_id, "bbox": bbox, "parts": parts, "tiles": tiles}, fh, separators=(",", ":"))


def places(index):
    """(part, offset) of every tile of an index, in its order."""
    part, left, offset, out = 0, index["parts"][0], 0, []
    for t in index["tiles"]:
        if left == 0:
            part, offset = part + 1, 0
            left = index["parts"][part]
        out.append((part, offset))
        offset += t[2]
        left -= 1
    return out


def needed(tiles, box):
    """Tiles of every level that touch box = (s, w, n, e) in degrees (same rule in the apps)."""
    s, w, n, e = box
    def touches(t):
        ts, tw, side = tile_box(t[0], t[1])
        return ts < n and ts + side > s and tw < e and tw + side > w
    return [t for t in tiles if touches(t)]


def bundle(folder, dest, box):
    """b"KRB1", u32 count, then per tile: u8 level, u32 tile, u32 length; then the .krt files."""
    with open(os.path.join(folder, "indice.json")) as fh:
        index = json.load(fh)
    where = {(t[0], t[1]): p for t, p in zip(index["tiles"], places(index))}
    tiles = needed(index["tiles"], box)
    head, body = [b"KRB1", struct.pack("<I", len(tiles))], []
    for level, tile, length, sha in tiles:
        part, offset = where[(level, tile)]
        with open(os.path.join(folder, f"calles-{part}.bin"), "rb") as fh:
            fh.seek(offset)
            krt = fh.read(length)
        assert hashlib.sha256(krt).hexdigest() == sha
        head.append(struct.pack("<BII", level, tile, len(krt)))
        body.append(krt)
    with open(dest, "wb") as fh:
        fh.write(b"".join(head + body))
    print(f"{dest}: tiles={len(tiles)} bytes={os.path.getsize(dest)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("pbf"); b.add_argument("out"); b.add_argument("--id", required=True)
    b.add_argument("--exclude", action="append", default=[], help=".poly area to leave out (repeatable)")
    b.add_argument("--jobs", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    u = sub.add_parser("bundle")
    u.add_argument("folder"); u.add_argument("dest"); u.add_argument("--bbox", required=True)
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.pbf, a.out, a.id, a.exclude, a.jobs)
    else:
        bundle(a.folder, a.dest, tuple(map(float, a.bbox.split(","))))


if __name__ == "__main__":
    sys.exit(main())

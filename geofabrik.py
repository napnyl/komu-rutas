#!/usr/bin/env python3
"""Checks a downloaded Geofabrik extract against the MD5 that Geofabrik publishes
next to it (<url>.md5), fetched over HTTPS with certificate verification.

    python3 -I scripts/map/packs/geofabrik.py check ecuador-latest.osm.pbf \\
        https://download.geofabrik.de/south-america/ecuador-latest.osm.pbf

Exit codes: 0 = matches, 2 = does not match (download again: "-latest" files are
replaced daily, so a mismatch right after a new extract appears is normal), 1 = error.
Only https://download.geofabrik.de/ URLs are accepted.
"""
import hashlib, re, sys, time, urllib.request

ALLOWED_PREFIX = "https://download.geofabrik.de/"


def published_md5(url, attempts=3):
    if not url.startswith(ALLOWED_PREFIX) or ".." in url:
        raise ValueError(f"not a Geofabrik download URL: {url}")
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url + ".md5", headers={"User-Agent": "komu-map-builder"})
            with urllib.request.urlopen(req, timeout=60) as resp:       # HTTPS, default cert checks
                text = resp.read(4096).decode("ascii", "replace")
            return parse_md5(text)
        except (OSError, ValueError):
            if attempt == attempts:
                raise
            time.sleep(10 * attempt)


def parse_md5(text):
    m = re.match(r"\s*([0-9a-fA-F]{32})\b", text)
    if not m:
        raise ValueError("unexpected .md5 file")
    return m.group(1).lower()


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv):
    if len(argv) != 4 or argv[1] != "check":
        print(__doc__, file=sys.stderr)
        return 1
    _, _, path, url = argv
    try:
        expected = published_md5(url)
        actual = file_md5(path)
    except (OSError, ValueError) as e:
        print(f"MD5 check failed for {url}: {e}", file=sys.stderr)
        return 1
    if actual != expected:
        print(f"MD5 mismatch for {url}: got {actual}, Geofabrik publishes {expected}", file=sys.stderr)
        return 2
    print(f"md5 ok {actual} {url.rsplit('/', 1)[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

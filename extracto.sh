#!/usr/bin/env bash
# Downloads one Geofabrik extract and checks it against the MD5 published next to it.
#   extracto.sh <url> <file.osm.pbf> [china.poly]
set -euo pipefail
URL="$1"; PBF="$2"; CHINA="${3:-}"

# Goes on where it was cut. A machine that Geofabrik refuses 4 times in a row gives up.
bajar() {
  local rechazos=0 salida
  for _ in $(seq 1 40); do
    salida=0
    curl -sfL -C - --connect-timeout 30 --speed-limit 50000 --speed-time 60 -o "$2" "$1" || salida=$?
    [ "$salida" = 0 ] && return 0
    echo "curl: $salida ($(stat -c %s "$2" 2>/dev/null || echo 0) bytes)"
    if [ "$salida" = 7 ]; then rechazos=$((rechazos + 1)); else rechazos=0; fi
    [ "$rechazos" -lt 4 ] || return 1
    sleep 20
  done
  return 1
}

[ -z "$CHINA" ] || bajar https://download.geofabrik.de/asia/china.poly "$CHINA"
listo=""
for _ in 1 2 3 4 5 6; do
  [ -n "$listo" ] || bajar "$URL" "$PBF"
  listo=1; salida=0
  python3 geofabrik.py check "$PBF" "$URL" || salida=$?
  [ "$salida" != 0 ] || exit 0
  # 2: Geofabrik changed it while it downloaded. 1: the .md5 could not be read; keep the file.
  [ "$salida" != 2 ] || { rm -f "$PBF"; listo=""; }
  sleep 60
done
exit 1

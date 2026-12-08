#!/bin/bash
# usage: dwgprep.sh name.dwg  -> name.json (+ .json.pkl with text injected from the DXF) + name.dxf
# LibreDWG: set LIBREDWG_HOME (folder with bin/ and lib/) or have dwgread / dwg2dxf on PATH.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -n "$LIBREDWG_HOME" ]; then export PATH="$LIBREDWG_HOME/bin:$PATH" LD_LIBRARY_PATH="$LIBREDWG_HOME/lib:$LD_LIBRARY_PATH"; fi
PY="${PYTHON:-python3}"
n="${1%.dwg}"; n="${n%.DWG}"
timeout 400 dwgread -O JSON -o "$n.json" "$1" >/dev/null 2>&1 || true
timeout 400 dwg2dxf -y -o "$n.dxf" "$1" >/dev/null 2>&1 || true
[ -s "$n.json" ] || { echo "dwgread produced no JSON" >&2; exit 2; }
"$PY" "$HERE/jfix.py" "$n.json"
if [ -s "$n.dxf" ]; then "$PY" "$HERE/dxftext.py" "$n"; fi

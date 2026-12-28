#!/usr/bin/env bash
# Offline replay of verification/ian_multi_server (Part A).
#
# Checks every archived file and the reused Ian session against their
# SHA-256, re-runs the reference check, the buoy selection, the analysis and
# the figures from the archive, and compares every output with
# results/SHA256SUMS. Exits non-zero on any mismatch. Needs no network:
# analysis and the coastline extraction use the standard library; the figures use the pinned plotting set
# from the uv cache (--offline).
set -euo pipefail
PKG="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$PKG/../.." && pwd)"   # the package sits in verification/
cd "$PKG"
PY="${PYTHON:-python3}"
FIGPY=(uv run --offline --no-project --isolated --managed-python --python 3.13.12
       --with-requirements scripts/requirements-figures.txt python -I)
if ! "${FIGPY[@]}" -c 'import matplotlib' 2> /dev/null; then
  echo "The figures need Python 3.13.12 and the pinned plotting packages in the uv cache." >&2
  echo "Run this once, online, in $PKG, then start again:" >&2
  echo "  uv run --no-project --isolated --managed-python --python 3.13.12 \\" >&2
  echo "    --with-requirements scripts/requirements-figures.txt python -c 'import matplotlib'" >&2
  exit 1
fi

echo "[1/8] archive checksums (archive/MANIFEST.sha256)"
sha256sum --quiet --strict -c archive/MANIFEST.sha256
echo "[2/8] reused Ian session (read in place, never written)"
echo "cc8b52830f23ca98be0ea932e196accc2775490cb6c55542608f9f6ee4fcf1bd  $ROOT/verification/ian_cross_server/session_record.json" \
  | sha256sum --quiet --strict -c -
echo "[3/8] HDOB format quotations"
"$PY" -I scripts/check_references.py
echo "[4/8] buoy selection"
"$PY" -I scripts/select_buoy.py
echo "[5/8] analysis"
"$PY" -I scripts/analyze_part_a.py
echo "[6/8] coastline from the archived Natural Earth file (the one non-MCP input)"
"$PY" -I scripts/coastline.py
echo "[7/8] figures"
"${FIGPY[@]}" scripts/make_figures.py > /dev/null
echo "[8/8] outputs against results/SHA256SUMS"
sha256sum --quiet --strict -c results/SHA256SUMS
echo "OK: every output matches"

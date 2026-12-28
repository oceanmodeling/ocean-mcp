#!/usr/bin/env bash
# Repeat WP5 offline from the archives: no request reaches NOAA or any data host.
#
#   ./run_all.sh                  # everything (about 4 h, of which the sessions take 2.2 h)
#   SESSIONS=skip ./run_all.sh    # reuse the archived session transcripts; redo all analysis
#   JOBS=1 ./run_all.sh           # replay sessions at a time (default 1)
#
# Inputs: data/archive/{models,coops,refonly,meta,templates} (bodies identified by SHA-256 in each
# index.json), phase0/coops (CO-OPS station lists), data/raw/vdatum_grids (step 4), data/raw/models
# (step 5), the WP1 archive ../safeguards_comparison/data/archive/base (steps 2 and 8) and
# ../stofs_v31_boston/data/coops (step 8). Those that Git does not hold are listed in ../INPUTS.tsv;
# step 0 checks them all and copies missing ones from the data deposit if OCEAN_MCP_DEPOSIT names
# its unpacked folder (../README.md).
# Python environments are built from environment/*.freeze.txt if missing (needs PyPI or a uv
# cache, never NOAA). MCP sessions run in replay mode inside `unshare -rn`; any replay miss or
# network attempt makes a session invalid and fails the run. `unshare -rn` needs an ordinary Linux
# host; with SESSIONS=skip it is not used.
set -euo pipefail
V="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WP1="$V/../safeguards_comparison/data/archive/base"
ENVS="$V/.envs"
PY="${PYTHON:-3.13.12}"   # uv downloads this version if the computer does not have it
JOBS="${JOBS:-1}"   # serial by default: parallel sessions crashed this host twice
WHEELS="$V/../wheels"   # one folder per wheel, named by the first 12 digits of its SHA-256
say() { printf '\n== %s\n' "$*"; }

say "0. inputs outside Git and archive bodies present and unchanged"
python3 -I "$V/../inputs.py" sampled_evaluation
python3 -I - "$V" <<'EOF'
import hashlib, json, sys
from pathlib import Path
V = Path(sys.argv[1]); bad = 0; n = 0
for a in ("models", "coops", "refonly", "meta", "templates"):
    doc = json.loads((V / "data/archive" / a / "index.json").read_text())
    for e in doc["entries"]:
        p = V / "data/archive" / a / e["response"]["body_file"]; n += 1
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != e["response"]["body_sha256"]:
            bad += 1; print("BAD", p)
print(f"{n} archived bodies checked, {bad} bad"); sys.exit(1 if bad else 0)
EOF
if [ "${SESSIONS:-run}" != "skip" ] && ! unshare -rn true; then
  echo "unshare -rn does not work here: use an ordinary Linux host, or SESSIONS=skip" >&2
  exit 1
fi

say "1. environments"
mkenv() {  # name, then install arguments
  local name="$1"; shift
  # .complete is written last, so an interrupted or failed build is not taken for a finished one
  [ -f "$ENVS/$name/.complete" ] && return 0
  local clear=()   # replace only what is an environment
  [ -f "$ENVS/$name/pyvenv.cfg" ] && clear=(--clear)
  uv venv -q "${clear[@]}" -p "$PY" "$ENVS/$name"
  VIRTUAL_ENV="$ENVS/$name" uv pip install -q "$@"
  touch "$ENVS/$name/.complete"
}
mkenv ref -r "$V/environment/ref.freeze.txt"
mkenv vdatum -r "$V/environment/vdatum.freeze.txt"
mkenv harness -r "$V/environment/harness.freeze.txt"
mkenv stofs030post "$WHEELS/ba4edc2e05a5/stofs_mcp-0.3.0-py3-none-any.whl" \
  "$WHEELS/b7c6d76b4e23/erddap_mcp-0.1.3-py3-none-any.whl" \
  "$WHEELS/7d359c4f7bb8/ww3_mcp-0.1.3-py3-none-any.whl" \
  -r <(grep -v ' @ file:' "$V/environment/cpost.freeze.txt")
mkenv stofs020 -r "$V/environment/stofs020.freeze.txt"
mkenv coops -r "$V/environment/coops.freeze.txt"
R="$ENVS/ref/bin/python"

say "2. pre-freeze self-test of the reference (previously seen WP1 files)"
"$R" -I "$V/reference/selftest_wp1.py" "$WP1" "$V/run_log/repeat/selftest"

say "3. reference classification: windows (0,49.7], (0,24.8], (0,48]; 2D noanomaly"
A=(--models "$V/data/archive/models" --coops "$V/data/archive/coops" --meta "$V/data/archive/meta" --lists "$V/phase0/coops")
"$R" -I "$V/reference/classify.py" "${A[@]}" --out "$V/reference/results/w49_7"
"$R" -I "$V/reference/classify.py" "${A[@]}" --out "$V/reference/results/w24_8" --lead-end 24.8
"$R" -I "$V/reference/classify.py" "${A[@]}" --out "$V/reference/results/w48" --lead-end 48
"$R" -I "$V/reference/classify.py" "${A[@]}" --out "$V/reference/results/noanomaly_w49_7" --only-variant cwl.noanomaly
# The uncompressed cases.jsonl are not committed; their gzip copies are. GNU gzip -n (no name,
# no time) -6 reproduces the committed copies byte for byte; results/SHA256SUMS checks them.
for d in w49_7 w24_8 w48 noanomaly_w49_7; do
  gzip -n -6 -c "$V/reference/results/$d/cases.jsonl" > "$V/reference/results/$d/cases.jsonl.gz"
done

say "4. A1 datum consistency (offline VDatum)"
mkdir -p "$V/results/a1"
"$ENVS/vdatum/bin/python" -I "$V/reference/a1_datum_consistency.py" --run "$V/results/a1/datum_consistency.json"

say "5. block containment and the pre-session scan (acquisition record)"
python3 -I "$V/phase2/check_blocks.py"
"$R" -I "$V/phase2/scan_requests.py"

if [ "${SESSIONS:-run}" != "skip" ]; then
  say "6. MCP sessions in replay mode (unshare -rn), $JOBS at a time"
  # run_sessions.py skips sessions that its log lists as finished, and the log of the archived runs
  # is committed. Start from nothing, unless an earlier full run of this script was interrupted.
  if [ ! -f "$V/run_log/.replay_unfinished" ]; then
    rm -rf "$V"/run_log/sessions/{stofs030,stofs020,coops011} \
      "$V"/run_log/{sessions_run.jsonl,sessions_done.json,runtime_projection.json}
    touch "$V/run_log/.replay_unfinished"
  fi
  "$R" -I "$V/phase2/build_sessions.py" "$V/reference/results/w49_7/cases.jsonl"
  nice -n 19 python3 -I "$V/phase2/run_sessions.py" --jobs "${JOBS}"
  rm "$V/run_log/.replay_unfinished"
elif [ -f "$V/run_log/.replay_unfinished" ]; then
  echo "A full run was interrupted, so the archived transcripts are partly replaced. Finish it without" >&2
  echo "SESSIONS=skip, or restore run_log/ from Git and delete run_log/.replay_unfinished." >&2
  exit 1
fi

say "7. Study 1 grading and tables"
"$R" -I "$V/analysis/study1_outcomes.py"
gzip -n -6 -c "$V/results/study1/outcomes.jsonl" > "$V/results/study1/outcomes.jsonl.gz"   # committed copy, as in step 3
"$R" -I "$V/analysis/study1_report.py"

say "8. Study 2, Study 3, human check"
"$R" -I "$V/analysis/study2_run.py"
"$R" -I "$V/analysis/study2_tables.py"
"$R" -I "$V/analysis/posthoc_leverage.py" > /dev/null   # post hoc, labelled as such in REPORT.md 2.8
"$R" -I "$V/analysis/study3_boston.py" > /dev/null
"$R" -I "$V/human_check/draw.py" > /dev/null

say "9. regenerated results against the committed checksums"
(cd "$V" && sha256sum -c results/SHA256SUMS --quiet) && echo "all results reproduced"

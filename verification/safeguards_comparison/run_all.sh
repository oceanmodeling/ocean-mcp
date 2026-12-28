#!/usr/bin/env bash
# Repeat the whole WP1 comparison offline: no request reaches NOAA or any data host.
#
#   ./run_all.sh                 # everything: Phase 0 proof, references, arms A-D, grading (v1),
#                                # WP1b: arm C-post and its gradings, WP1c: grader v2 on all arms,
#                                # then manuscript Table 4 (results/table4.{md,json})
#   UNTIL=wp1 ./run_all.sh       # stop after the original WP1 run (arms A-D)
#   UNTIL=wp1b ./run_all.sh      # stop after WP1b (arm C-post), before grader v2
#   UNTIL=ab ./run_all.sh        # stop after arms A and B are graded (no MCP arm is run)
#
# Inputs come only from data/archive (identified by SHA-256 in data/manifest.json). Those that
# Git does not hold are listed in ../INPUTS.tsv; step 0 checks them all and copies missing ones
# from the data deposit if OCEAN_MCP_DEPOSIT names its unpacked folder (../README.md).
# Python environments are created from environment/*.freeze.txt if missing; that step
# needs PyPI (or a populated uv cache), never NOAA. All MCP sessions run in replay mode
# inside `unshare -rn` (no network namespace), except one Phase 0 session that tests the
# launcher's own guard against network access (step 2), and a session with any replay miss or
# network attempt is invalid and fails the run. This needs an ordinary Linux host that lets a
# user create namespaces; the default Docker settings do not.
#
# Variables: OCEAN_MCP_DEPOSIT (see above), ENVS (default .envs/), PYTHON (interpreter for new
# environments; default 3.13.12, the version recorded in the results).
# Transcripts and answers of MCP sessions are committed. They are deleted before the sessions
# run, so that a session that fails cannot be graded on an old transcript.
set -euo pipefail
V="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENVS="$(realpath -m "${ENVS:-$V/.envs}")"
PYTHON="${PYTHON:-3.13.12}"   # uv downloads this version if the computer does not have it
BOSTON="$V/../stofs_v31_boston"
UNTIL="${UNTIL:-all}"
WHEELS="$V/../wheels"   # one folder per wheel, named by the first 12 digits of its SHA-256

say() { printf '\n== %s\n' "$*"; }

say "0. inputs outside Git, archive bodies, committed results, and network isolation"
python3 -I "$V/../inputs.py" safeguards_comparison
python3 -I "$V/tools/verify_archive.py" "$V"
python3 -I "$V/../compare_results.py" safeguards_comparison --count 163 --save
if ! unshare -rn true; then
  echo "unshare -rn does not work here: run this on an ordinary Linux host, not in a default container" >&2
  exit 1
fi

say "1. environments ($ENVS)"
mkenv() {  # name, then extra install arguments
  local name="$1" key f; shift
  # The key covers the interpreter, the arguments and the content of every listed file. An
  # environment is reused only if it was finished with the same key.
  key=$(cd "$V"; { printf '%s\n' "$PYTHON" "$@"; for f in "$@"; do if [ -f "$f" ]; then cat "$f"; fi; done; } | sha256sum)
  if [ -f "$ENVS/$name/.complete" ] && [ "$(cat "$ENVS/$name/.complete")" = "$key" ]; then return 0; fi
  if [ -e "$ENVS/$name" ] && [ ! -f "$ENVS/$name/.complete" ] && [ ! -f "$ENVS/.$name.building" ]; then
    echo "$ENVS/$name exists and was not made by this script. Delete it, or set ENVS to another folder." >&2
    return 1
  fi
  mkdir -p "$ENVS"; touch "$ENVS/.$name.building"
  uv venv -q --clear -p "$PYTHON" "$ENVS/$name"
  # Run in $V, because uv splits the value of -c at spaces and so needs a relative path there.
  (cd "$V" && VIRTUAL_ENV="$ENVS/$name" uv pip install -q "$@")
  echo "$key" > "$ENVS/$name/.complete"; rm "$ENVS/.$name.building"
}
mkenv armab -r "$V/environment/armab.freeze.txt"
mkenv harness -r "$V/environment/harness.freeze.txt"
mkdir -p "$ENVS"; grep -v '^stofs-mcp' "$V/environment/stofs030.freeze.txt" > "$ENVS/stofs030.txt"
mkenv stofs030 "$WHEELS/29fcb737d21f/stofs_mcp-0.3.0-py3-none-any.whl" -r "$ENVS/stofs030.txt"
mkenv stofs020 -r "$V/environment/stofs020.freeze.txt"
mkenv coops -r "$V/environment/coops.freeze.txt"
mkenv erddap -r "$V/environment/erddap.freeze.txt"
mkenv ww3_012 -r "$V/environment/ww3_012.freeze.txt"
# No ww3_013 environment: at Phase 2 start (2026-11-06) no ww3-mcp 0.1.3 candidate existed,
# so the original arm C records R7 as "candidate not available". The candidate is used by
# arm C-post (steps 7-8), in its own environment.

say "2. Phase 0: Boston replay through MCP, fail-loud checks"
rm -rf "$V/run_log/repeat/phase0/sessions"
python3 -I "$V/tools/make_phase0_specs.py" "$V" "$ENVS" "$V/run_log/repeat/phase0"
phase0() {  # expected exit code (0 valid, 3 invalid as intended), session folder, command
  local expected="$1" name="$2" code=0; shift 2
  "$@" "$V/run_log/repeat/phase0/sessions/$name" || code=$?
  [ "$code" = "$expected" ] || { echo "Phase 0 session $name: exit $code, expected $expected" >&2; return 1; }
}
SESSION=("$ENVS/harness/bin/python" "$V/replay/run_session.py")
SPEC="$V/run_log/repeat/phase0/spec"
phase0 0 boston_stofs030_replay unshare -rn "${SESSION[@]}" "${SPEC}_boston_stofs030.json"
phase0 0 stofs020_smoke unshare -rn "${SESSION[@]}" "${SPEC}_stofs020_smoke.json"
phase0 3 stofs030_failloud unshare -rn "${SESSION[@]}" "${SPEC}_stofs030_failloud.json"
phase0 3 ww3_012_failloud unshare -rn "${SESSION[@]}" "${SPEC}_ww3_012_failloud.json"
# This one runs outside the network namespace on purpose: only the guard inside the launcher can
# block it. To record that the network is reachable, run_session.py opens a connection to two public
# name servers and sends no data.
phase0 3 erddap_dnsguard "${SESSION[@]}" "${SPEC}_erddap_dnsguard.json"
python3 -I "$V/phase0/verify_phase0.py" "$V/run_log/repeat" "$BOSTON" > "$V/run_log/repeat/phase0_check.json"
python3 -c "import json,sys; r=json.load(open(sys.argv[1])); print('phase0 passed:', r['phase0_passed']); sys.exit(0 if r['phase0_passed'] else 1)" "$V/run_log/repeat/phase0_check.json"

say "3. synthetic mutations, references, grader self-test"
"$ENVS/armab/bin/python" -I "$V/synthetic/make_synthetic.py" "$V" > /dev/null
"$ENVS/armab/bin/python" -I "$V/references/derive_references.py" "$V" "$BOSTON" > /dev/null
python3 -I "$V/references/build_references.py" "$V"
python3 -I "$V/references/amend_references.py" "$V"
python3 -I "$V/grader/test_grader.py" "$V" | tail -1

say "4. arms A and B (no Ocean-MCP package importable)"
"$ENVS/armab/bin/python" -I "$V/arms/A/arm_a.py" "$V" > /dev/null
"$ENVS/armab/bin/python" -I "$V/arms/B/arm_b.py" "$V" > /dev/null
python3 -I "$V/grader/grade.py" "$V" --arms A,B > /dev/null
python3 -I "$V/grader/grade_amended.py" "$V" --arms A,B > /dev/null
[ "$UNTIL" = "ab" ] && { say "stopped after arms A and B (UNTIL=ab); the results were not checked against results/SHA256SUMS"; exit 0; }

say "5. arms C and D: real MCP stdio sessions, replay, no network"
# The runner looks for a ww3-mcp 0.1.3 wheel in the folder where it was built at that time.
# Pass an empty placeholder root so the original run sees the Phase 2 start state (none).
PHASE2_ROOT="$(mktemp -d)"
rm -rf "$V"/run_log/sessions/{C,D} "$V"/results/answers/{C,D}
"$ENVS/harness/bin/python" "$V/arms/C_D/run_mcp_arms.py" "$V" "$PHASE2_ROOT" "$ENVS" --arms C,D
rmdir "$PHASE2_ROOT"

say "6. grading, all arms (frozen references, then amended)"
python3 -I "$V/grader/grade.py" "$V" --arms A,B,C,D > /dev/null
python3 -I "$V/grader/grade_amended.py" "$V" --arms A,B,C,D
python3 -I "$V/grader/grade_sensitivity.py" --selftest | tail -1
python3 -I "$V/grader/grade_sensitivity.py" "$V" --arms A,B,C,D
python3 -I "$V/tools/build_report_tables.py" "$V"
[ "$UNTIL" = "wp1" ] && { say "stopped after the original WP1 run (UNTIL=wp1); the results were not checked against results/SHA256SUMS"; exit 0; }

say "7. WP1b: arm C-post (0.3.0 post-fix) environment and sessions"
mkenv cpost "$WHEELS/ba4edc2e05a5/stofs_mcp-0.3.0-py3-none-any.whl" \
  "$WHEELS/b7c6d76b4e23/erddap_mcp-0.1.3-py3-none-any.whl" \
  "$WHEELS/7d359c4f7bb8/ww3_mcp-0.1.3-py3-none-any.whl" "coops-mcp==0.1.1" \
  -c environment/cpost.constraints.txt
rm -rf "$V/run_log/sessions/Cpost" "$V/results/answers/Cpost"
"$ENVS/harness/bin/python" "$V/arms/C_post/run_c_post.py" "$V" "$ENVS/cpost"

say "8. WP1b grading: frozen grader with C-post, A1, A2 (kept separate), A3, tables"
python3 -I "$V/grader/grade.py" "$V" --arms A,B,C,D,Cpost > /dev/null
python3 -I "$V/grader/grade_amended.py" "$V" --arms A,B,C,D,Cpost > /dev/null
python3 -I "$V/grader/grade_sensitivity.py" "$V" --arms A,B,C,D,Cpost > /dev/null
for e in json csv md; do cp "$V/results/sensitivity_A2.$e" "$V/results/sensitivity_A2_with_Cpost.$e"; done
python3 -I "$V/grader/grade_sensitivity.py" "$V" --arms A,B,C,D > /dev/null   # restore the WP1 file
python3 -I "$V/grader/grade_r7_a3.py" --selftest | tail -1
python3 -I "$V/grader/grade_r7_a3.py" "$V" --arms A,B,C,D,Cpost > /dev/null
python3 -I "$V/tools/build_wp1b_tables.py" "$V" > /dev/null
[ "$UNTIL" = "wp1b" ] && { say "stopped after WP1b (UNTIL=wp1b); the results were not checked against results/SHA256SUMS"; exit 0; }

say "9. WP1c: grader v2 (self-tests, fairness check, then grading of all five result sets)"
python3 -I "$V/grader/v2/test_grade_v2.py" "$V" | tail -1
python3 -I "$V/grader/v2/fairness_check.py" "$V" | tail -1   # exits non-zero, stopping the run, if it fails
python3 -I "$V/grader/v2/build_tables_v2.py" "$V" > /dev/null

say "10. manuscript Table 4 from the v1 and v2 grades (read-only over results/)"
# Reads results/grades_*.json, tasks/tasks.json and the arm D R7 session; writes only the two
# files below. Stops the run if its cross-checks against results/table_counts_v2.csv fail.
python3 -I "$V/tools/make_table4.py" "$V" --json "$V/results/table4.json" > "$V/results/table4.md"
grep -q 'counts reproduce results/table_counts_v2.csv ([0-9]* cells): yes' "$V/results/table4.md"
grep -q 'served body is the frozen input = True' "$V/results/table4.md"
say "11. results, references and synthetic inputs against the committed ones"
python3 -I "$V/../compare_results.py" safeguards_comparison --count 163

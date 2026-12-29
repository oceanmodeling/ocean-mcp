#!/usr/bin/env bash
# Repeat the whole test offline: references, grader, issue #173, the 22 rows on nhc-mcp 0.1.1 and on the
# new version, the check of every storm, and the check on real captures. No request reaches NOAA.
#
#   ./run_all.sh
#
# Step 0 puts the files that Git does not hold in place (../INPUTS.tsv): the two best-track files and the
# wheel of the new version. Set OCEAN_MCP_DEPOSIT to the unpacked data deposit (../README.md).
# Step 1 creates the three environments if they are missing; that needs PyPI or a filled uv cache.
# The rows run in a network namespace without a network (unshare -rn), as in safeguards_comparison/.
# The last step compares every result with the committed one.
#
# Variables: OCEAN_MCP_DEPOSIT (see above), ENVS (default .envs/), PYTHON (default 3.13.12).
set -euo pipefail
P="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENVS="$(realpath -m "${ENVS:-$P/.envs}")"
PYTHON="${PYTHON:-3.13.12}"
WHEEL="$(cd "$P/.." && echo wheels/b5f44fd3baca/nhc_mcp-0.2.0-py3-none-any.whl)"
COUNT=55   # files in results/SHA256SUMS
export PYTHONDONTWRITEBYTECODE=1

say() { printf '\n== %s\n' "$*"; }

say "0. inputs outside Git, and network isolation"
python3 -I "$P/../inputs.py" nhc_safeguards
python3 -I "$P/../compare_results.py" nhc_safeguards --count "$COUNT" --save
unshare -rn true || { echo "unshare -rn does not work here: run this on an ordinary Linux host" >&2; exit 1; }

say "1. environments ($ENVS)"
mkenv() {  # name, then the arguments of uv pip install
  local name="$1" key; shift
  key=$( (cd "$P"; printf '%s\n' "$PYTHON" "$@"; cat environment/*.txt) | sha256sum)
  if [ "$(cat "$ENVS/$name/.complete" 2> /dev/null)" = "$key" ]; then return 0; fi
  uv venv -q --clear -p "$PYTHON" "$ENVS/$name"
  (cd "$P" && VIRTUAL_ENV="$ENVS/$name" uv pip install -q "$@")
  echo "$key" > "$ENVS/$name/.complete"
}
mkdir -p "$ENVS"
mkenv nhc011 -r environment/nhc011.freeze.txt
mkenv nhc020 "../$WHEEL" -r environment/dependencies.txt
mkenv nhc011_tests -r environment/nhc011.freeze.txt -r environment/pytest.txt

say "2. rows, expected values, grader"
(cd "$P" && python3 -I make_rows.py && python3 -I reference_reader.py && python3 -I test_grade.py)

say "3. issue #173 on 0.1.1: two of the four tests must fail"
cd "$P/../.."
{ echo "# pytest, nhc-mcp 0.1.1 from PyPI, before any change to the package"
  "$ENVS/nhc011_tests/bin/python" -m pytest -q -p no:cacheprovider --tb=line \
    -o asyncio_default_fixture_loop_scope=function \
    verification/nhc_safeguards/issue_173/test_issue_173.py 2>&1 | sed "s#$PWD/##g; s# in [0-9.]*s##"
} > "$P/issue_173/result_0.1.1.txt" || true
tail -1 "$P/issue_173/result_0.1.1.txt"

say "4. the 22 rows on 0.1.1 and on the new version"
rows() {  # environment, result folder
  unshare -rn "$ENVS/$1/bin/python" "$P/run_rows.py" "$P/results/$2"
  python3 -I "$P/grade.py" "$P/results/$2"
}
rows nhc011 baseline_0.1.1
rows nhc020 final_0.2.0

say "5. every storm of both best-track files"
unshare -rn "$ENVS/nhc020/bin/python" "$P/check_every_storm.py" "$P/results/every_storm" 2> /dev/null

say "6. real captures of NHC's active-storms file"
"$ENVS/nhc020/bin/python" "$P/check_captures.py" "$P/results/captures" 2> /dev/null

say "7. are the old fields still there?"
python3 -I "$P/compare_versions.py" | head -1

say "8. every result against the committed one"
python3 -I "$P/../compare_results.py" nhc_safeguards --count "$COUNT"

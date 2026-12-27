#!/usr/bin/env bash
# Recompute the script-graded axes from the archived scrubbed transcripts, collect the archived
# labels of the reading pass (a model; not rerun),
# rebuild every table, and check the results against the committed SHA-256 list (DESIGN.md 9).
# No network, no model call. The model runs themselves are not repeatable.
set -euo pipefail
cd "$(dirname "$0")"
echo "1. integrity of the archived runs"
sha256sum -c --quiet runs/SHA256SUMS
echo "2. script-graded axes"
python3 scripts/grade_script.py
echo "3. reading-pass packets and outputs (collected, not regraded)"
python3 scripts/reading_pass.py --collect > /dev/null
echo "4. tables"
python3 scripts/build_tables.py > /dev/null
python3 scripts/amend_a3.py > /dev/null
python3 scripts/make_blind.py agree results/blind/blind_key.json results/blind/GRADING_FORM.csv > /dev/null
python3 scripts/amend_a4.py > /dev/null
python3 scripts/amend_a5.py > /dev/null
python3 scripts/resolve_blind.py > /dev/null
python3 scripts/final_counts.py > /dev/null
echo "5. results against the committed SHA-256 list"
sha256sum -c results/SHA256SUMS
echo "6. privacy"
python3 scripts/check_privacy.py
echo "run_all.sh: all checks passed"

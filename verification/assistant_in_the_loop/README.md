# Assistant in the loop

A small test with a language model as the MCP client: twelve fixed questions, two Claude models,
five runs each, graded on five axes (`DESIGN.md`). Results and limitations: `REPORT.md`.

## Layout

| Path | What it is |
|---|---|
| `DESIGN.md`, `AMENDMENTS.md` | the frozen design and the changes made after the freeze |
| `config/` | questions, run order, system prompt, reading rubric, dependency lock of the run environment |
| `scripts/aitl_launcher.py` | launcher wrapper around the unchanged WP1 replay launcher |
| `scripts/record_archives.py`, `data/archive/` | the two supplementary archives and the script that recorded them |
| `scripts/gate_reference.py`, `results/gate_reference.json` | the reference-path gate passed before the first run |
| `scripts/run_models.py` | the runner (raw output is written outside the repository) |
| `scripts/scrub.py`, `scripts/check_privacy.py`, `scripts/test_check_privacy.py` | the scrubbing rule, its check and the tests of the check |
| `runs/<run_id>/` | one scrubbed run: transcript, launcher HTTP logs, live-fetch indexes, metadata, reading-pass packet and output |
| `scripts/grade_script.py`, `scripts/reading_pass.py`, `scripts/build_tables.py` | grading and tables |
| `results/` | grades, counts, tables, in `blind/` the 40 answers given to the author with model names hidden, the author's grades, the key (sealed before the grades came back, committed after) and the agreement, the tool definitions the runs received and the A3 tables |
| `scripts/final_counts.py`, `results/final_tables.md` | the counts as first graded and final, side by side |
| `scripts/amend_a4.py`, `scripts/amend_a5.py` | amendments A4 (both days of a date range) and A5 (five numbers that passed on value alone) |
| `scripts/resolve_blind.py`, `results/blind/resolution.md` | how the disagreements between the reading pass and the author were settled |
| `scripts/amend_a3.py`, `config/a3_decisions.json` | amendment A3: the "from tool descriptions" Numbers label |
| `defects/` | two server defects found while preparing the test |

## Reproduce

```
./run_all.sh
```

works offline from `runs/`: it recomputes the axes graded by script, collects the archived labels of
the reading pass (a model; not rerun),
rebuilds the tables and checks them against `results/SHA256SUMS`. It needs only Python 3 and
committed files. The model runs are not repeatable; to run them again you would need the
environment (`scripts/make_env.py`), the archives and a Claude subscription login; the answers would
differ. `python3 ../inputs.py PACKAGE` places the archive bodies that Git does not hold, for
`safeguards_comparison`, `sampled_evaluation` and, with `--all`, `assistant_in_the_loop`.

# WP1: scientific-safeguards comparison (Ocean-MCP)

**Status: complete (Phases 0 to 3).** The results and the proposed manuscript text are in `REPORT.md`.

| Step | Commit |
|---|---|
| Design freeze: tasks, references, grader | `5d84c13` |
| Arms A and B: code and outputs; amendment A1 | `96fd7f8` |
| Phase 2 start: amendment A2 (sensitivity) and the rule-3 validation, before arms C and D | `53d0f3f` |
| Arms C and D, grading, report | `e74f02b` |
| WP1b: amendment A3 (R7, both readings) | `fe1cac5` |
| WP1b: arm C-post (0.3.0 post-fix) sessions and gradings | `03509ee` |
| WP1b: report revision | `45c68df` |
| WP1c: grader v2 (`grader/v2/`), fairness check, v2 tables, report | `3a3ccd3` and the commit after it |

Before publication, the names of two referenced source documents were changed in these commits (to `MANUSCRIPT_SECOND_REVIEW.md` and `manuscript-final-runs-2026-07-27.md`), and the recorded SHA-256 of `references/references.json` was updated to match; no task statement, input, reference value, tolerance, grader or result changed. The hashes above are the original ones; `REWRITTEN_COMMITS.tsv` gives the published hash of each.

**Edited on 2026-12-28.** In `environment/system.txt` the name of the author's computer was replaced by `<HOST>`. No version, setting or result changed.

Arms A and B and the gradings run with no Ocean-MCP package importable. Arms C and D are real MCP
stdio sessions in replay mode.

- `DESIGN.md`: the frozen design.
- `references/AMENDMENTS.md`: amendments A1 (a reference bug), A2 (sensitivity) and A3 (R7 reading).
- `grader/v2/CHANGES.md`: grader v2, five documented corrections of the frozen grader v1. v1 and its
  results are unchanged and reported first.
- **WP1b** added arm C-post (`arms/C_post/`, `results/answers/Cpost/`, `results/wp1b_*`). Run
  `UNTIL=wp1 ./run_all.sh` to reproduce only the original WP1 run.

## Layout

| Path | Contents |
|---|---|
| `replay/` | record and replay launcher (`ocean_replay_launcher.py`); MCP session harness; input seeding and fetching |
| `phase0/` | proof that archived Boston results reproduce through a real MCP session in replay mode |
| `data/archive/` | replay archives (`base/`, `synthetic/S1..S5/`): `index.json` and bodies under their SHA-256. NetCDF bodies are not committed |
| `data/manifest.json` | every input: URL, SHA-256, retrieval time, origin |
| `synthetic/` | the controlled mutations S1 to S5 (deterministic) |
| `tasks/` | `tasks.json`: statements, inputs, archive stacks, exact MCP calls for arms C and D |
| `references/` | `references.json` (frozen), `computed_values.json`, the derivation script, amendments |
| `grader/` | `grade.py` (three axes), `adapters.py` (MCP responses to answers), self-tests |
| `arms/` | `A/arm_a.py`, `B/arm_b.py`, `C_D/run_mcp_arms.py`, `common/archive_io.py` |
| `results/` | `answers/<arm>/<task>.json`, `grades_*.{csv,json,md}`, `counts_*.json` |
| `run_log/` | input fetch log, arm logs, session transcripts and HTTP logs, repeat runs |
| `environment/` | `pip freeze` of every environment; `system.txt` |

## Repeat everything offline

```bash
./run_all.sh            # Phase 0, references, arms A to D, grading
UNTIL=ab ./run_all.sh   # stop after arms A and B
```

- It needs an ordinary Linux host that lets a user create network namespaces (`unshare -rn`). Docker
  with its default settings does not; the script then stops at step 0.
- The inputs that Git does not hold (9 NetCDF files and 4 server wheels) are listed in
  `../INPUTS.tsv`. Step 0 checks them and copies missing ones from the data deposit named by
  `OCEAN_MCP_DEPOSIT` (`../README.md`, "Inputs outside Git").
- `ENVS` defaults to `.envs/`. Missing environments are built from `environment/*.freeze.txt`. This
  needs PyPI, never NOAA.
- No data request leaves the machine. Sessions run in replay mode inside `unshare -rn`, except one
  Phase 0 session that tests the launcher's own guard. That one opens a connection to two public name
  servers, to record that the network is reachable, and sends no data.
- Without the deposit, the five files of `data/archive/base/bodies/` can be downloaded from the URLs in
  `../INPUTS.tsv` to the listed paths. `synthetic/make_synthetic.py`, in an environment built from
  `environment/armab.freeze.txt`, then makes the four synthetic files. Step 0 checks them all. The
  wheels have no other source, except erddap-mcp 0.1.3, which is the file on PyPI.
- The last step compares every result, including Table 4 (`results/table4.{md,json}`), with the
  committed files listed in `results/SHA256SUMS` (`../README.md`, "What a pass means").

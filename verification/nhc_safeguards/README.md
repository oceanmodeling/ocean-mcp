# Five scientific safeguards for nhc-mcp, tested against rules written before the code

22 tool calls, answered by `nhc-mcp` from archived or constructed files, and graded against expected values that
were fixed before the package was changed. `DESIGN.md` has the safeguards, the rows and their limits.

| Path | Contents |
|---|---|
| `DESIGN.md` | the safeguards as testable statements, the row table, the form of a response, the grading |
| `make_rows.py`, `rows.json` | the rows; the expected values of the live tools, typed by hand |
| `reference_reader.py`, `references/expected.json` | expected values of the best-track and search rows, read from the archived files without nhc_mcp |
| `grade.py`, `test_grade.py` | the grader and its self-tests |
| `build_inputs.py`, `data/sources/`, `data/archive/` | the inputs; each index entry says whether a body is archived or constructed |
| `run_rows.py`, `replay/clock_launcher.py` | one MCP session per row, without a network and with a fixed clock |
| `documents/nhc_documents.json` | every NHC document used: URL, access time, SHA-256, quotes |
| `issue_173/` | the test that reproduces issue #173 on 0.1.1, and its result |
| `check_every_storm.py` | the best-track tool against the reference reader, for all 3,250 storms |
| `compare_versions.py` | is every old field of 0.1.1 still there with an identical value? |
| `results/` | `baseline_0.1.1`, `first_run_0.2.0` (before any fix; not repeated by `run_all.sh`), `final_0.2.0`, `every_storm`, `old_fields.json` |
| `REPORT.md` | the results |

## Repeat everything

```bash
export OCEAN_MCP_DEPOSIT=/path/to/unpacked/deposit   # two best-track files and one wheel; see ../README.md
./run_all.sh
```

It takes about one minute. The first run needs PyPI for the two environments, never NOAA. It needs an ordinary Linux host, because
the sessions run in a network namespace of their own (`unshare -rn`).

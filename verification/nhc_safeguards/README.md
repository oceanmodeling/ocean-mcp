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
| `results/` | the result of each run |

## Repeat the baseline

```bash
export OCEAN_MCP_DEPOSIT=/path/to/unpacked/deposit   # for the two best-track files; see ../README.md
python3 -I ../inputs.py nhc_safeguards
uv venv -p 3.13.12 .envs/nhc011
VIRTUAL_ENV=.envs/nhc011 uv pip install -r environment/nhc011.freeze.txt
python3 -I reference_reader.py && python3 -I test_grade.py
unshare -rn .envs/nhc011/bin/python run_rows.py run_log/repeat/baseline
python3 -I grade.py run_log/repeat/baseline
```

It takes less than a minute. No request leaves the computer.

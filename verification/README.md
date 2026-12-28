# Verification packages

Each folder is a self-contained record of one verification or evaluation of the Ocean-MCP servers:
its inputs (or their SHA-256), the scripts, the results and a report (`REPORT.md`). None of them is
part of a server package, and CI does not run them.

| Folder | What it is | Run |
|---|---|---|
| [`stofs_v31_boston/`](stofs_v31_boston/) | STOFS-2D-Global and STOFS-3D-Atlantic v3.1 at Boston (CO-OPS 8443970): one fixed, archived cycle, independent statistics and the figure | From the repository root: `uv run --project servers/stofs-mcp python verification/stofs_v31_boston/scripts/02b_replay_tools_offline.py` (offline replay). The full sequence is in `REPORT.md`, section "Reproduction". |
| [`ian_cross_server/`](ian_cross_server/) | Hurricane Ian (2022): one client holding two MCP sessions (nhc-mcp and coops-mcp) runs a fixed tool sequence | `python3 -I verification/ian_cross_server/replay_offline.py` (offline, standard library only) |
| [`safeguards_comparison/`](safeguards_comparison/) | 18 data tasks answered four ways (two without Ocean-MCP, two through real MCP sessions in replay mode) and graded against frozen references | `cd verification/safeguards_comparison && ./run_all.sh` |
| [`sampled_evaluation/`](sampled_evaluation/) | Sampled evaluation of the stofs-mcp 0.3.0 safeguards over archived STOFS-2D and STOFS-3D cycles and CO-OPS stations | `cd verification/sampled_evaluation && SESSIONS=skip ./run_all.sh` reuses the archived sessions; without `SESSIONS=skip` every MCP session is replayed, which takes hours |
| [`regression_stofs_0.3.0/`](regression_stofs_0.3.0/) | The stofs-mcp fixes made after the sampled evaluation, their regression checks against the two evaluations, and a full offline repeat of the sampled evaluation | Report and evidence only; see `REPORT.md` |

## Inputs that are not in Git

- Large data bodies (STOFS NetCDF station files, archived CO-OPS responses) are not committed. Each
  is identified by URL and SHA-256 in its package's `manifest.json` or `index.json`.
  `stofs_v31_boston/scripts/00_fetch_inputs.py` and `safeguards_comparison/replay/fetch_inputs.py`
  restore them and check each SHA-256.
- The two evaluation packages install the server wheels they tested, from `wheels/`, which
  `inputs.py` fills (next section).

## Inputs outside Git

`INPUTS.tsv` lists every input file that is not in this repository, with its size, SHA-256, source,
retrieval time and licence. Three packages need such files or use them in part:

| Package | Needed by `run_all.sh` | Other files |
|---|---|---|
| `safeguards_comparison/` | 9 NetCDF files (103 MB), 4 server wheels | |
| `sampled_evaluation/` | 90 NetCDF files (1.7 GB), 2,555 CO-OPS responses (1.1 GB), 1 CO-OPS station list, 2 VDatum grids (72 MB), 5 NetCDF files and 3 wheels shared with the package above | HTTP logs of the 121 archived sessions (39 MB) |
| `stofs_v31_boston/` | (no `run_all.sh`) | 2 NetCDF files shared with the packages above, 49 GRIB files (56 MB) |
| `assistant_in_the_loop/` | none | 2 HURDAT2 files (11 MB), used to record the archive |

They are meant for a separate data deposit, which is not published yet. Its folders mirror this one.
With the deposit unpacked in a folder:

```
export OCEAN_MCP_DEPOSIT=/path/to/unpacked/deposit
cd verification/safeguards_comparison && ./run_all.sh
cd ../sampled_evaluation && SESSIONS=skip ./run_all.sh
```

- Step 0 of each script runs `inputs.py`. It checks every listed file by size and SHA-256, copies a
  missing one from the deposit to the place where the scripts read it, and stops with the full list
  if anything is missing or different. The copies take about 3 GB. Git ignores them.
- `OCEAN_MCP_DEPOSIT` is the only variable to set, and it is not needed once the files are in place.
- `python3 inputs.py PACKAGE --all` also places the files in the last column.

What the scripts need besides these files:

- `uv`, and access to PyPI on the first run, to build the pinned Python environments. The figures of
  `ian_multi_server/` and `breadth_examples/` need Python 3.13.12 and 11 plotting packages in the
  `uv` cache; their scripts print the command that fetches them once.
- `safeguards_comparison/` needs an ordinary Linux host. It runs every MCP session in a network
  namespace of its own (`unshare -rn`), so that no request can leave the machine. The host must let a
  user create namespaces. Docker with its default settings does not, and the script then stops at
  step 0. The same holds for `sampled_evaluation/` without `SESSIONS=skip`.

## Layout history

The packages were first committed at the repository root as `verification_<name>/`, and
`regression_stofs_0.3.0/` as `verification_post_wp5/`. They were moved here in one commit that
changed no file content; the next commit fixed the paths that the move affected. Reports,
transcripts and logs written before the move keep the paths of that time. No commit hash changed.
Until 2026-12-28 the scripts of the two evaluation packages still pointed to folders of the author's
computer for some inputs; they now read everything from this folder.

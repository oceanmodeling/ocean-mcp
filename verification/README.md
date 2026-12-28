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
  `stofs_v31_boston/scripts/00_fetch_inputs.py` restores the files of that package and checks each
  SHA-256.
- The two evaluation packages install the server wheels they tested, from `wheels/`, which
  `inputs.py` fills (next section).

## Inputs outside Git

`INPUTS.tsv` lists every input file that is not in this repository, with its size, SHA-256, source,
retrieval time and licence. Four packages have such files:

| Package | Needed by `run_all.sh` | Other files |
|---|---|---|
| `safeguards_comparison/` | 9 NetCDF files (103 MB), 4 server wheels | |
| `sampled_evaluation/` | 90 NetCDF files (1.7 GB), 2,555 CO-OPS responses (1.1 GB), 1 CO-OPS station list, 2 VDatum grids (72 MB), 5 NetCDF files and 3 wheels shared with the package above | HTTP logs of the 121 archived sessions (39 MB) |
| `stofs_v31_boston/` | (no `run_all.sh`) | 2 NetCDF files shared with the packages above, 49 GRIB files (56 MB) |
| `assistant_in_the_loop/` | none | 2 HURDAT2 files (11 MB) of the archive `ian2022`. Only new model runs need them, together with the inputs of the two evaluation packages |

They are meant for a separate data deposit, which is not published yet. Its folders mirror this one.
With the deposit unpacked in a folder:

```
export OCEAN_MCP_DEPOSIT=/path/to/unpacked/deposit
cd verification/safeguards_comparison && ./run_all.sh
cd ../sampled_evaluation && SESSIONS=skip ./run_all.sh     # about 100 minutes; about 4 h without skip
```

- Step 0 of each script runs `inputs.py`. It checks every listed file by size and SHA-256, copies a
  missing one from the deposit to the place where the scripts read it, and stops with the full list
  if anything is missing or different. The copies take about 3 GB. Git ignores them.
- `OCEAN_MCP_DEPOSIT` is the only variable to set, and it is not needed once the files are in place.
- `python3 inputs.py PACKAGE --all` also places the files in the last column. A full run of
  `sampled_evaluation/` replaces its HTTP logs; delete the new ones to place the archived ones again.

- The path of the clone must not contain a space for `sampled_evaluation/` (a limit of the PROJ library).

What a pass means:

- `safeguards_comparison/`: every MCP session ran in this run, and every result, reference and
  synthetic input equals the committed one.
- `sampled_evaluation/` with `SESSIONS=skip`: the archived transcripts are the committed ones, and all
  analysis from them gives the committed results. No MCP session runs. Without `SESSIONS=skip`, all 121
  sessions are replayed as well.
- "Equals" means identical, or identical except for the last digits of decimal numbers. These can
  depend on the processor, because the numerical library uses different code on different ones.
  `compare_results.py` lets a number differ by less than 1e-12 of its value, or by less than 1e-12
  if it is smaller than 0.001. All other text, whole numbers and the structure of a file must match
  exactly. The last lines of the output say whether a run was identical or passed only within the
  tolerance, and name the files. A larger difference fails and both values are shown.
- Figures are compared byte for byte, in every package.
- `ian_multi_server/`, `breadth_examples/` and `assistant_in_the_loop/` require identical files. They
  gave identical files also when the code for older processors was forced.

All of this was tested on x86-64 Linux only (WSL 2, Ubuntu 24.04, one computer; other x86-64
processors only by forcing the libraries to use their code). ARM and macOS were not tested.

What the scripts need besides these files:

- `uv`, and network access on the first run: `uv` downloads Python 3.13.12 if the computer does not
  have it, and the pinned packages from PyPI. The figures of `ian_multi_server/` and
  `breadth_examples/` need the pinned plotting packages in the `uv` cache; their scripts print the
  command that fetches them once.
- `safeguards_comparison/` needs an ordinary Linux host. It runs its MCP sessions in a network
  namespace of their own (`unshare -rn`), so that they cannot reach the network; one session, which
  tests the launcher's own guard, runs outside it on purpose. The host must let a user create
  namespaces. Docker with its default settings does not, and the script then stops at step 0. The
  same holds for `sampled_evaluation/` without `SESSIONS=skip`.

## Layout history

The packages were first committed at the repository root as `verification_<name>/`, and
`regression_stofs_0.3.0/` as `verification_post_wp5/`. They were moved here in one commit that
changed no file content; the next commit fixed the paths that the move affected. Reports,
transcripts and logs written before the move keep the paths of that time. No commit hash changed.
Until 2026-12-28 the `run_all.sh` of the two evaluation packages still read some inputs from other
folders of the author's computer; each `run_all.sh` now reads its inputs from this folder. Two scripts
that recorded the archive of `safeguards_comparison/` (`replay/seed_archive.py` and
`tools/build_manifest.py`) keep their original sources and cannot be repeated from a clone.

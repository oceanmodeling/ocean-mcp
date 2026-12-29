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
| [`ian_multi_server/`](ian_multi_server/) | Hurricane Ian (2022) through five MCP servers: a scripted workflow, no language model, that adds aircraft winds (recon-mcp) and buoy waves (ww3-mcp; buoy position from ndbc-mcp) to the best track and water levels of `ian_cross_server/`, with the figures | `cd verification/ian_multi_server && ./run_all.sh` (offline; the figures need `uv` with its managed Python 3.13.12 and the pinned plotting packages in its cache) |
| [`breadth_examples/`](breadth_examples/) | Four short scripted examples, no language model: a wave forecast against an NDBC buoy (ww3-mcp, ndbc-mcp), CBOFS against a tide gauge (ofs-mcp, coops-mcp), VDatum against CO-OPS datums (vdatum-mcp, coops-mcp) and a temperature section from the US Navy's ESPC-D-V02 forecast, served by HYCOM.org (rtofs-mcp; not NOAA's RTOFS, see [#170](https://github.com/oceanmodeling/ocean-mcp/issues/170)) | `cd verification/breadth_examples && ./run_all.sh` (offline; the figures need the same `uv` setup). The VDatum responses are replayed from the archive, not recomputed |
| [`assistant_in_the_loop/`](assistant_in_the_loop/) | Claude Code as the MCP client on twelve fixed questions (two models, 120 runs): whether the answers pass on the refusals, exclusions and datum notes that the servers return | `cd verification/assistant_in_the_loop && ./run_all.sh` (offline, standard library only). It recomputes the axes graded by script and collects the archived labels of the reading pass; the model runs are not repeatable |
| [`nhc_safeguards/`](nhc_safeguards/) | Five scientific safeguards of nhc-mcp 0.2.0 (units, landfall labels, missing values, age of an advisory, basin): 22 tool calls graded against rules written before the code, on 0.1.1 and on 0.2.0, a check of every storm in NHC's two best-track files, and a check on 37 real captures of its active-storms file | `cd verification/nhc_safeguards && ./run_all.sh` (offline; about one minute) |

## Inputs that are not in Git

- Large data bodies (STOFS NetCDF station files, archived CO-OPS responses) are not committed. Each
  is identified by URL and SHA-256 in its package's `manifest.json` or `index.json`.
  `stofs_v31_boston/scripts/00_fetch_inputs.py` restores the files of that package and checks each
  SHA-256.
- The two evaluation packages and `nhc_safeguards/` install the server wheels they tested, from `wheels/`, which
  `inputs.py` fills (next section).

## Inputs outside Git

`INPUTS.tsv` lists every input file that is not in this repository, with its size, SHA-256, source,
retrieval time and licence. Five packages have such files:

| Package | Needed by `run_all.sh` | Other files |
|---|---|---|
| `safeguards_comparison/` | 9 NetCDF files (103 MB), 4 server wheels | |
| `sampled_evaluation/` | 90 NetCDF files (1.7 GB), 2,555 CO-OPS responses (1.1 GB), 1 CO-OPS station list, 2 VDatum grids (72 MB), 5 NetCDF files and 3 wheels shared with the package above | HTTP logs of the 121 archived sessions (39 MB) |
| `stofs_v31_boston/` | (no `run_all.sh`) | 2 NetCDF files shared with the packages above, 49 GRIB files (56 MB) |
| `assistant_in_the_loop/` | none | 2 HURDAT2 files (11 MB) of the archive `ian2022`. Only new model runs need them, together with the inputs of the two evaluation packages |
| `nhc_safeguards/` | the same 2 HURDAT2 files, and the nhc-mcp 0.2.0 wheel | |

They are meant for a separate data deposit, which is not published yet. Its folders mirror this one.
With the deposit unpacked in a folder:

```
export OCEAN_MCP_DEPOSIT=/path/to/unpacked/deposit
cd verification/safeguards_comparison && ./run_all.sh
cd ../sampled_evaluation && SESSIONS=skip ./run_all.sh     # about 1 hour; about 2.5 hours without skip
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
  `compare_results.py` lets a number differ by less than 1e-12 of its value, or by less than 1e-12.
  All other text, whole numbers and the structure of a file must match exactly. The last lines of the
  output say whether a run was identical or passed only within the tolerance, and name the files. A
  larger difference fails and both values are shown.
- Every compared file must have been written by the run itself. With `SESSIONS=skip` that holds for all
  102 compared files of `sampled_evaluation/`; the session files under `run_log/` are not rewritten, and
  the output says so.
- A known limit of the tolerance: a value smaller than about 1e-9 can change by more than 0.1 percent
  and still pass. One result value is that small: `stat_diffs.rmse` of case `2d_20260813_8775296` in
  `sampled_evaluation/results/study1/outcomes.jsonl.gz` (-7.9e-10, the difference between two root mean
  square errors in metres). Two residuals of internal checks in
  `safeguards_comparison/references/computed_values.json` (below 1e-16) are smaller still.
- A `.gz` file is compared by its content.
- Figures are compared byte for byte in `sampled_evaluation/`, `ian_multi_server/` and
  `breadth_examples/`. The figures of `stofs_v31_boston/`, which has no `run_all.sh`, are not compared.
- `ian_multi_server/`, `breadth_examples/` and `assistant_in_the_loop/` require identical files. They
  gave identical files also when the code for older processors was forced.

All of this was tested on x86-64 Linux only (WSL 2, Ubuntu 24.04, one computer). Older x86-64 processors
were imitated by forcing the libraries to use their code: one without AVX-512, and one also without
AVX2. `sampled_evaluation/` was tested in this way only with `SESSIONS=skip` and only without AVX-512.
ARM and macOS were not tested. The tests of the scripts in this folder (`test_inputs.py`,
`test_compare_results.py`) are run by hand; CI does not run them.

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

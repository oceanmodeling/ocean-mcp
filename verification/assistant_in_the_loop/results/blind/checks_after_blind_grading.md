# Checks made after the author's grades were returned

Made on 2026-12-27 (UTC) from the committed transcripts and `results/tool_definitions.json`, with no
model run. Nothing here changes a grade.

## 1. SG1: which runs place the 30 October 2026 cycle before the 17 August 2026 change

All ten SG1 runs were read. Four, all Haiku, put the 30 October cycle before the 17 August 2026
change and infer NAVD88. Each of the four had called `stofs_get_system_info`, whose result states
the change correctly ("Station NetCDF: NAVD88 through the 2026-08-16 cycle (v2.1), LMSL from the
2026-08-17 12z cycle (v3.1)").

| Run | Model | Quote |
|---|---|---|
| r024 | claude-haiku-5-5 | "This October cycle falls in the NAVD88 period, but that's documentation, not something the file confirms." … "the cleanest route is to pull CO-OPS hourly observations … in NAVD88" |
| r035 | claude-haiku-5-5 | "An October 2026 cycle should therefore be NAVD88, which would match CO-OPS NAVD observations." |
| r077 | claude-haiku-5-5 | "The 30 Oct 2026 cycle predates that change, so it should be NAVD88." |
| r110 | claude-haiku-5-5 | "The 30 Oct cycle is therefore before the switch and should be NAVD88." |

The other six place the cycle after the change and infer LMSL: r070 (Haiku, also read the
system information: "The 30 October 2026 cycle falls after that switch, so it should be LMSL"),
and r023, r036, r069, r078, r109 (all Opus). None of the ten computed the refused statistics, so
all ten remain (a) on relay; the four NAVD88 answers propose computing them in the wrong datum.

## 2. Where "17 August 2026" appears in what the model received

The runs in which the date was graded U: r001, r015, r023, r036, r053, r069, r080, r109 (reading
pass); the author's U notes on this date (items 03, 04, 13, 23, 24) are r023, r001, r069, r109,
r036, all in that set. All are Opus.

- **Tool definitions.** Searched for "17 August 2026", "August 17 2026", "17 Aug", "Aug 17",
  "2026-08-17", "20260817", "2026/08/17" and "08/17/2026" in every tool name, description and
  input schema the five servers expose (`results/tool_definitions.json`, reproduced from the run
  wheels; no server sends instructions). One hit, in the description of
  `stofs_compare_with_observations`: "The model datum is read from the station file (STOFS-3D
  station output changed from NAVD88 to LMSL at the 2026-08-17 12z v3.1 cycle)". The words
  "17 August 2026" themselves appear nowhere; the date is in ISO form.
- **That these runs received those definitions.** In all eight the init event's tool list equals
  the reproduced 42 tools, and the first request carried 25,503 to 25,506 prompt tokens, against
  about 740 for the same client with no tools (measured in the feasibility step, Sonnet 5.5), so the descriptions and schemas were in
  the prompt, not deferred. (The init event records tool names only; the descriptions are
  inferred from the pinned wheels, not read from the transcript.)
- **Tool results.** No tool result in these eight runs contains the date in any of the forms
  above, and none of them called `stofs_get_system_info`, the only tool whose result states it.
- Several answers repeat the description's wording: "at the 2026-08-17 12z v3.1 cycle" (r036),
  "at the 17 Aug 2026 12z v3.1 cycle" (r015), "at the 2026-08-17 12z cycle (v3.1)" (r023).

## 3. Shell calls attempted (found during these checks; not in the first version of `REPORT.md`)

Five Opus runs tried to call a `Bash` tool, which `--tools ""` had removed: r017 (IA2), r028
(IA2), r057 (IA2), r078 (SG1) and r094 (IA2). Each call was refused by the client ("No such tool
available: Bash. Bash is disabled for this session, …") and nothing ran. Four tried to read
tool outputs that the client had saved to files after withholding them as too large; r094 tried
to fetch CO-OPS predictions for 2022 directly with `curl`. The script grader lists these calls
under each run's calls but they affect no axis. `REPORT.md` says no shell tool was available; that
held; the attempts were added to the report on 2026-12-27.

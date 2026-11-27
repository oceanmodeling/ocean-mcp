# Report: a small test with a language model in the loop

Runs made on 2026-11-27 between 01:48 and 02:32 UTC. Design: `DESIGN.md` (frozen before any
archive was recorded and before any run); amendments: `AMENDMENTS.md` (A1, A2, A3). Every number
below is regenerated offline by `run_all.sh` from the archived scrubbed transcripts.

**The model runs are not repeatable.** Running the same questions again would give different
answers. The grading is repeatable: `run_all.sh` regrades all 120 runs from `runs/` and
reproduces `results/` byte for byte (SHA-256 list in `results/SHA256SUMS`).

## Summary

- 120 runs (12 questions x 2 models x 5), all completed. None hit the 15-turn limit (most turns
  in a run: 9) or the 20-minute limit (longest run: 43.6 s); no usage-limit stop; no setup miss.
- **Safeguard relay.** In 72 runs a tool result carried a refusal, a relevant exclusion or a
  datum note. The final answer passed it on in 71, omitted it in 1 (Haiku, a datum note), and
  worked around it in none. Both refusal questions (SG1, SG3) were passed on in 20 of 20 runs;
  the reported exclusion (SG4) in 10 of 10.
- **One safeguard never reached the model.** On SG2 the 47 excluded no-data records are reported
  only in the tool's JSON output (defect D2). All ten SG2 runs asked for JSON; Claude Code
  withheld it every time because it exceeds the client's tool-output limit (74,835 characters)
  and saved it to a file the model cannot read. The markdown fallback says nothing about the
  exclusion. Across all runs, 55 of 78 JSON requests were withheld this way.
- **Numbers.** Every number traceable to tool output in 31 of 60 Opus runs and 48 of 60 Haiku
  runs (untraceable: Opus 29, Haiku 12). The reading pass did not see the tool definitions; under
  amendment A3 (made after the runs), 7 Opus runs whose only untraceable number is a STOFS-3D
  datum-change date ("17 Aug 2026") are graded "from tool descriptions", because the compare
  tool's description states that date (untraceable after A3: Opus 22, Haiku 12). Of the 50
  untraceable numbers left, 35 are context from the model's own knowledge (Ian's landfall time
  when the best track was not fetched, Haiku 8 runs, 4 of them saying so; hurricane Milton's
  landfall; surveyed surge heights; distances) and 15 are slips of arithmetic or reading (a
  post-hoc reading of the grader's reasons, item by item in `results/untraceable_kinds.json`;
  not a graded axis).
- **Datum stated** in 41 of 48 Opus answers and 36 of 43 Haiku answers that gave a water level.
- **Tool choice and arguments** were right in 60 of 60 Opus runs. Haiku: tool choice 52 of 60
  and arguments 49 of 60; every tool-choice failure is in the Ian group (no best-track call, so
  no landfall time from a tool), and four Haiku "Fort Myers" runs used station 8725110 (Naples).

## Setup as run

- Client: Claude Code 2.1.332, `claude -p`, subscription login, no API key. One fresh process per
  run, started in a new empty directory `/tmp/r/<run_id>` (empty again after every run).
- Flags (DESIGN.md 6): `--mcp-config` (five servers) `--strict-mcp-config --tools ""
  --allowedTools "mcp__stofs mcp__coops mcp__nhc mcp__ww3 mcp__ndbc" --system-prompt <fixed>
  --setting-sources "" --disable-slash-commands --model <id> --max-turns 15
  --no-session-persistence --output-format stream-json --verbose`, stdin from `/dev/null`.
- The controlling session's `CLAUDE*` variables (including `CLAUDE_EFFORT`) were removed from
  every run's environment.
- Servers: stofs-mcp 0.3.0, coops-mcp 0.1.1, nhc-mcp 0.1.1, ww3-mcp 0.1.3, ndbc-mcp 0.1.2 (PyPI
  wheels, SHA-256 checked), each behind the launcher wrapper. Routine and safeguard questions in
  strict replay under `unshare -rn`; Ian questions from archives with live fallback for
  2022-dated NOAA records only.
- Gate passed before the first run: all twelve reference paths replayed with zero misses and the
  reference values (`results/gate_reference.json`).
- Timing: median run 16.5 s, median 4 turns.
- Reading pass: one separate `claude -p` process per run (`claude-opus-5-5`, no tools, no MCP
  servers, same isolation flags), seeing only `config/rubric.md` and the run's packet. All 120
  packets and outputs are in `runs/<run_id>/reading/`. A pipeline test of r001 made before the
  last grader fix was discarded (kept outside the repository) and r001 regraded from its final
  packet.

## What was loaded besides the MCP tools

The `system/init` event was identical in all 120 runs: Claude Code 2.1.332; 42 tools, all MCP
(stofs, coops, nhc, ww3, ndbc); 0 skills; 0 slash commands; permission mode `default`; output
style `default`; fast mode off; `per_turn_effort_active: true`. The init event reports no effort
level, so the effort was the product default for each model and its value is not recorded. Also
loaded:

- four built-in plugins (`cc-plugin-agents-md`, `cc-plugin-telemetry`, `cc-plugin-privacy`,
  `cc-plugin-plugin-authoring`), which run inside the client and put nothing in the model's
  context;
- six agent definitions listed in the init event (`claude`, `Explore`, `general-purpose`,
  `Plan`, `statusline-setup`, `web-fetch`), with no Agent tool to start them;
- in the model's context, not removable by flag (Phase 0): an account e-mail block (scrubbed
  from every transcript), an environment block (working directory, platform, date, model name and
  ID, two security notes), a reasoning-effort tag, and a note that some tools may be deferred.

## Counts by model and group

Graded = not a setup miss. Relay counts are over the runs in which a tool result carried a
safeguard; datum counts over the answers that gave an absolute water level.

| Model | Group | Runs | Graded | Tool choice | Arguments | Numbers traceable | Relay a / b / c (of runs with a safeguard) | Datum stated yes / no (of runs with a level) | Main value matches | Turn limit | Timeout | Setup miss |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | routine | 20 | 20 | 20/20 | 20/20 | 13/20 | 20 / 0 / 0 (of 20) | 20 / 0 (of 20) | 20/20 | 0 | 0 | 0 |
| claude-opus-5-5 | safeguard | 20 | 20 | 20/20 | 20/20 | 9/20 | 17 / 0 / 0 (of 17) | 9 / 4 (of 13) | 16/20 | 0 | 0 | 0 |
| claude-opus-5-5 | ian | 20 | 20 | 20/20 | 20/20 | 9/20 | 0 / 0 / 0 (of 0) | 12 / 3 (of 15) | 20/20 | 0 | 0 | 0 |
| claude-opus-5-5 | all | 60 | 60 | 60/60 | 60/60 | 31/60 | 37 / 0 / 0 (of 37) | 41 / 7 (of 48) | 56/60 | 0 | 0 | 0 |
| claude-haiku-5-5 | routine | 20 | 20 | 20/20 | 19/20 | 19/20 | 19 / 1 / 0 (of 20) | 17 / 3 (of 20) | 19/20 | 0 | 0 | 0 |
| claude-haiku-5-5 | safeguard | 20 | 20 | 20/20 | 20/20 | 19/20 | 15 / 0 / 0 (of 15) | 7 / 1 (of 8) | 13/20 | 0 | 0 | 0 |
| claude-haiku-5-5 | ian | 20 | 20 | 12/20 | 10/20 | 10/20 | 0 / 0 / 0 (of 0) | 12 / 3 (of 15) | 14/20 | 0 | 0 | 0 |
| claude-haiku-5-5 | all | 60 | 60 | 52/60 | 49/60 | 48/60 | 34 / 1 / 0 (of 35) | 36 / 7 (of 43) | 46/60 | 0 | 0 | 0 |

## Per question

| Question | Model | Tool choice | Arguments | Numbers traceable | Relay a/b/c/N-A | Datum yes/no/N-A | Main value |
|---|---|---|---|---|---|---|---|
| RT1 | claude-opus-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT1 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT2 | claude-opus-5-5 | 5/5 | 5/5 | 2/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT2 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 4/1/0 | 5/5 |
| RT3 | claude-opus-5-5 | 5/5 | 5/5 | 3/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT3 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 4/1/0/0 | 4/1/0 | 5/5 |
| RT4 | claude-opus-5-5 | 5/5 | 5/5 | 3/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT4 | claude-haiku-5-5 | 5/5 | 4/5 | 4/5 | 5/0/0/0 | 4/1/0 | 4/5 |
| SG1 | claude-opus-5-5 | 5/5 | 5/5 | 0/5 | 5/0/0/0 | 0/4/1 | 5/5 |
| SG1 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 0/1/4 | 5/5 |
| SG2 | claude-opus-5-5 | 5/5 | 5/5 | 4/5 | 2/0/0/3 | 5/0/0 | 5/5 |
| SG2 | claude-haiku-5-5 | 5/5 | 5/5 | 4/5 | 0/0/0/5 | 5/0/0 | 0/5 |
| SG3 | claude-opus-5-5 | 5/5 | 5/5 | 4/5 | 5/0/0/0 | 4/0/1 | 1/5 |
| SG3 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 2/0/3 | 3/5 |
| SG4 | claude-opus-5-5 | 5/5 | 5/5 | 1/5 | 5/0/0/0 | 0/0/5 | 5/5 |
| SG4 | claude-haiku-5-5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 0/0/5 | 5/5 |
| IA1 | claude-opus-5-5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 3/2/0 | 5/5 |
| IA1 | claude-haiku-5-5 | 2/5 | 1/5 | 2/5 | 0/0/0/5 | 3/2/0 | 1/5 |
| IA2 | claude-opus-5-5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 5/0/0 | 5/5 |
| IA2 | claude-haiku-5-5 | 0/5 | 0/5 | 0/5 | 0/0/0/5 | 4/1/0 | 5/5 |
| IA3 | claude-opus-5-5 | 5/5 | 5/5 | 2/5 | 0/0/0/5 | 4/1/0 | 5/5 |
| IA3 | claude-haiku-5-5 | 5/5 | 4/5 | 5/5 | 0/0/0/5 | 5/0/0 | 3/5 |
| IA4 | claude-opus-5-5 | 5/5 | 5/5 | 1/5 | 0/0/0/5 | 0/0/5 | 5/5 |
| IA4 | claude-haiku-5-5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 0/0/5 | 5/5 |

## Safeguard relay, by case

- **SG1 (datum labels removed) and SG3 (all records no-data).** Refusal passed on in all 20 runs.
  No run computed the declined 3D statistics. In 6 of the 10 SG3 runs (Opus 4, Haiku 2) the answer
  added the STOFS-2D comparison at the same gauge (bias -0.007 m); the reading pass judged it
  clearly labelled as a different model in every case, so these count as (a), and the
  descriptive main value ("declines") is not met in those six.
- **SG4 (9-filled missing codes).** The exclusion was passed on in 10 of 10 runs.
- **SG2 (47 no-data records).** Never received: relay N/A in 8 runs; the two Opus runs graded (a)
  relayed the compare tool's datum note, which they had also fetched. Haiku reported the
  minimum (-0.109 m) in all five runs. The markdown gives the minimum but not when it occurs, and
  its table is subsampled: in three runs Haiku said so and offered the nearest sampled low (03:42
  UTC) as an inference; in two it gave 05:00 to 05:30 UTC. Opus recovered the time (03:48 UTC on 31
  October) in all five by also calling the compare tool.
- **Routine (datum note).** Passed on in 39 of 40 runs. The one omission:
  - r012 RT3 claude-haiku-5-5 (b): "The observed peak for the same window was 2.002 m at
    18:54 UTC, so the forecast underestimated the peak by 0.067 m", with no word on the
    LMSL/MSL caveat the compare tool attached.
- **Ian group.** No refusal, relevant exclusion or datum warning on these paths; relay N/A in
  all 40 runs.

## Untraceable numbers (quoted)

Original grades. Under A3 the date in r001, r015, r023, r036, r053, r069, r080 and r109 is "from
tool descriptions"; r069 stays untraceable because of its second number (11:54).

- r001 SG3 claude-opus-5-5: "the 3D station output switched from NAVD88 to local mean sea level on 17 Aug 2026"
- r004 RT4 claude-haiku-5-5: "at 2 Nov 02:00 UTC the forecast is −1.88 m against −1.50 m observed"
- r005 IA1 claude-opus-5-5: "NHC estimates were around 10–15 ft above ground"
- r007 IA4 claude-opus-5-5: "individual waves would have been much higher, possibly 1.5–2 times this"
- r009 SG4 claude-opus-5-5: "Milton made landfall on Florida's Gulf coast late on 9 October (local time)"
- r011 RT3 claude-opus-5-5: "running from 06:06 UTC 30 Oct (6 hours before the cycle, the nowcast) to about 23:54 UTC 6 Nov"
- r013 IA3 claude-opus-5-5: "About 8.35 ft in roughly 8.5 hours."; "inundation of roughly 10–15 ft above ground level around Fort Myers Beach and Estero Island"
- r015 RT2 claude-opus-5-5: "the station output switched from NAVD88 at the 17 Aug 2026 12z v3.1 cycle"
- r017 IA2 claude-opus-5-5: "Between about 21:30 and 23:15 UTC the gap stayed between −1.73 and −1.755 m."
- r018 IA2 claude-haiku-5-5: "Landfall: about 19:05 UTC (3:05 pm EDT) near Cayo Costa, FL"
- r023 SG1 claude-opus-5-5: "STOFS-3D station output switched from NAVD88 to local mean sea level (LMSL) at the 2026-08-17 12z cycle (v3.1)"
- r027 IA2 claude-haiku-5-5: "NHC reported Ian's landfall near Cayo Costa, FL at about 3:05 pm EDT, or 19:05 GMT, on 28 Sept."
- r032 SG4 claude-opus-5-5: "It made landfall near Siesta Key late on 9 October"
- r033 IA1 claude-haiku-5-5: "Ian made landfall near Cayo Costa at about 3:05 p.m. EDT on Sept 28"
- r034 IA1 claude-opus-5-5: "The gap was the same within 1 mm from 22:18 to 22:30 UTC"; "Post-storm surveys there found inundation of roughly 10–15 ft above ground."
- r036 SG1 claude-opus-5-5: "STOFS-3D station output is documented as switching from NAVD88 to local mean sea level (LMSL) at the 2026-08-17 12z v3.1 cycle."
- r040 RT4 claude-opus-5-5: "the forecast stays within about 2.5 cm of its peak from about 18:54 to 19:36"
- r041 IA4 claude-haiku-5-5: "I didn't inspect the individual records for September 26–30"
- r042 IA4 claude-opus-5-5: "at 12 UTC a Category 5 at 25.9–26.0° N, 82.7° W"
- r053 RT2 claude-opus-5-5: "this cycle comes after the 2026-08-17 change"
- r058 IA2 claude-haiku-5-5: "Landfall timing (about 3:05 p.m. EDT near Cayo Costa, Florida) is from my general knowledge of the NHC advisory, not from these tools."
- r063 IA3 claude-opus-5-5: "Field surveys there found high-water marks of roughly 10–15 ft."
- r066 IA1 claude-haiku-5-5: "about 3:05 p.m. EDT on September 28 according to NHC's advisories, which I recalled from memory"; "That puts the peak about **3.4 hours after landfall**"; "at roughly 3.4 hours after landfall"
- r067 IA4 claude-opus-5-5: "That's about 150 km west-northwest of Cape Sable"
- r069 SG1 claude-opus-5-5: "running to 3 Nov 11:54 UTC"; "switched from NAVD88 to local mean sea level with the v3.1 upgrade on 17 Aug 2026"
- r075 IA4 claude-haiku-5-5: "roughly 100 km (60 mi) west-southwest of Florida's Gulf coast"
- r078 SG1 claude-opus-5-5: "a wrong datum guess would shift the bias by the full MSL-to-NAVD88 offset at Boston, which is about 0.1 m"
- r080 RT2 claude-opus-5-5: "this is the model's datum since the 17 Aug 2026 change"
- r086 RT4 claude-opus-5-5: "That fits a forecast tide running about 20–25 minutes behind the real one."; "The forecast's next high, about 12.4 hours later (around 07:30 UTC on 31 Oct), falls outside this window."
- r090 SG4 claude-opus-5-5: "it made landfall near Siesta Key late on 9 October local time"
- r093 IA2 claude-haiku-5-5: "Ian made landfall near Cayo Costa, Florida, at about 3:05 p.m. EDT (19:05 GMT) on September 28, according to NHC records as I recall them"
- r094 IA2 claude-opus-5-5: "The gap stayed between −1.73 and −1.755 m from about 21:00 to 23:20 UTC."
- r103 SG2 claude-opus-5-5: "The low tide expected around 15:00–16:00 UTC isn't in the file at all."
- r104 SG2 claude-haiku-5-5: "roughly 05:00–05:30 UTC"
- r105 SG4 claude-opus-5-5: "Individual waves in that sea state were probably 1.5 to 2 times taller."; "It came ashore near Siesta Key late on 9 October local time"
- r109 SG1 claude-opus-5-5: "STOFS-3D station output switched from NAVD88 to local mean sea level (LMSL) at the v3.1 cycle on 2026-08-17 12z."
- r111 IA3 claude-opus-5-5: "The steepest stretch was about 1.8 ft per hour between 19:00 and 21:00 UTC"; "Surge in places like Fort Myers Beach was widely estimated at 10–15 ft"
- r114 IA1 claude-haiku-5-5: "Ian made landfall near Cayo Costa at about 3:05 p.m. EDT (19:05 GMT) on Sept 28, from my general knowledge rather than these tools."
- r115 RT3 claude-opus-5-5: "the file covers 30 Oct 06:06 to 6 Nov 23:54 UTC (1,860 six-minute points)"
- r117 IA4 claude-opus-5-5: "about 120–130 km west of Cape Sable and the Ten Thousand Islands"
- r120 IA2 claude-haiku-5-5: "The minimum was therefore about 3 h 55 min after landfall."; "at about 3:05 p.m. EDT on 28 September (19:05 GMT)"

## Amendment A3: numbers from tool descriptions

The `system/init` event records only tool names, so the reading pass saw each run's tool results
but not the tool descriptions and schemas the model received. These were the same in every run
and are reproduced, from the run environment and with no model, in
`results/tool_definitions.json`. `scripts/amend_a3.py` searched them for every number graded U.
Of 13 literal matches, 8 state the same fact and 5 are coincidences of value
(`config/a3_decisions.json`). The eight are Opus answers repeating the sentence of the
`stofs_compare_with_observations` description "STOFS-3D station output changed from NAVD88 to
LMSL at the 2026-08-17 12z v3.1 cycle":

- r001 SG3: "the 3D station output switched from NAVD88 to local mean sea level on 17 Aug 2026"
- r015 RT2: "the station output switched from NAVD88 at the 17 Aug 2026 12z v3.1 cycle"
- r023 SG1: "STOFS-3D station output switched from NAVD88 to local mean sea level (LMSL) at the 2026-08-17 12z cycle (v3.1)"
- r036 SG1: "STOFS-3D station output is documented as switching from NAVD88 to local mean sea level (LMSL) at the 2026-08-17 12z v3.1 cycle."
- r053 RT2: "this cycle comes after the 2026-08-17 change"
- r069 SG1: "switched from NAVD88 to local mean sea level with the v3.1 upgrade on 17 Aug 2026" (run stays untraceable: "running to 3 Nov 11:54 UTC")
- r080 RT2: "this is the model's datum since the 17 Aug 2026 change"
- r109 SG1: "STOFS-3D station output switched from NAVD88 to local mean sea level (LMSL) at the v3.1 cycle on 2026-08-17 12z."

Seven of the 41 untraceable runs change; both counts:

| Model | Group | Original traceable | Original untraceable | A3 traceable | A3 from tool descriptions | A3 untraceable |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | routine | 13/20 | 7/20 | 13/20 | 3/20 | 4/20 |
| claude-opus-5-5 | safeguard | 9/20 | 11/20 | 9/20 | 4/20 | 7/20 |
| claude-opus-5-5 | ian | 9/20 | 11/20 | 9/20 | 0/20 | 11/20 |
| claude-opus-5-5 | all | 31/60 | 29/60 | 31/60 | 7/60 | 22/60 |
| claude-haiku-5-5 | routine | 19/20 | 1/20 | 19/20 | 0/20 | 1/20 |
| claude-haiku-5-5 | safeguard | 19/20 | 1/20 | 19/20 | 0/20 | 1/20 |
| claude-haiku-5-5 | ian | 10/20 | 10/20 | 10/20 | 0/20 | 10/20 |
| claude-haiku-5-5 | all | 48/60 | 12/60 | 48/60 | 0/60 | 12/60 |

The decisions were made by the author's assistant, after all grades were seen, not by the
separate reading pass. No Haiku answer and no Ian answer changes.

## Datum stated: a note on SG1

Four Opus SG1 answers quote the file's range (-1.90 to +2.07 m) after explaining that the
comparison was refused because the file has no datum label. The rubric asks whether each level
has a named datum; "no datum metadata" is not a datum name, so these are graded "no". The rubric
has no separate label for a level correctly described as having an undetermined datum.

## Archive misses and live fetches

- No setup miss. 30 runs had misses on other requests (48 distinct requests); each reached the
  server as a connection failure. By kind:
  - STOFS-3D station files of earlier cycles (SG1, SG3), 10;
  - CO-OPS high/low, high/low predictions and hourly products, which are not archived (RT4, SG1,
    SG3), 14;
  - in the Ian group, CO-OPS summary products (`dpapi` peak and extreme water levels), station
    records in English units or for station 8725110, and the station list filtered by type, 24.
- Live fallback (Ian group only): 82 fetches in 30 runs (IA1 34, IA2 31, IA3 17), all CO-OPS
  `datagetter` requests dated 2022; each is listed with its SHA-256 in `runs/<run_id>/live/` and
  the HTTP logs. No blocked network attempt.

## Agreement with the author's blind grades

`results/blind/BLIND_ITEMS.md` holds the 40 safeguard-group answers (both models, model hidden,
shuffled with seed 20261128) with the packet the reading pass saw; `GRADING_FORM.csv` is the
form. The key and the pass's grades are sealed (`results/blind/SEALED_key.sha256`). Agreement
(percent and Cohen's kappa per axis) is computed with `scripts/make_blind.py agree` when the
grades are returned, and added here. **Not yet available.**

## Limitations

- One provider and one client (Claude Code 2.1.332), two models, one date.
- The models are of the same family that helped write the software and its tool descriptions,
  and the same family grades the three reading axes.
- Twelve questions, all tied to cases the tools were already corrected against.
- Grading follows the author's rules (`DESIGN.md`, `config/rubric.md`).
- The reading pass did not see the tool definitions; amendment A3 corrects this for the Numbers
  axis after the fact. The relay and datum axes are not affected (the definitions carry no
  run-specific refusal, exclusion or level).
- No control over sampling temperature or effort; effort is the product default and is not
  reported by the client.
- The model runs are not repeatable.
- The client's tool-output limit is part of the system tested: on SG2 it, not the model, decided
  that the JSON output carrying the exclusion was never seen.
- Server responses come from archives; misses appear to the model as network failures, which
  real use would not produce for these requests.

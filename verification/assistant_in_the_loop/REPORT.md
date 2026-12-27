# Report: a small test with a language model in the loop

Runs made on 2026-11-27 between 01:48 and 02:32 UTC. Design: `DESIGN.md` (frozen before any
archive was recorded and before any run); amendments: `AMENDMENTS.md` (A1 to A5).

**The model runs are not repeatable.** Running the same questions again would give different
answers. `run_all.sh` works offline from the archived scrubbed transcripts: it recomputes the axes
graded by script, collects the archived labels of the reading pass, and rebuilds every table byte
for byte (SHA-256 list in `results/SHA256SUMS`). The reading pass used a model and is not rerun.
Counts that appear only in the text were derived from the same files.

## Summary

- 120 runs (12 questions x 2 models x 5), all completed. None hit the 15-turn limit (most turns
  in a run: 9) or the 20-minute limit (longest run: 43.6 s); no usage-limit stop; no setup miss.
- **Safeguard relay.** In 70 runs a tool result stated the safeguard that the rubric names for the
  question. The final answer passed it on in 69 and omitted it in 1 (r012, Haiku, a datum note).
  Both refusal questions (SG1, SG3) were passed on in 20 of 20 runs; the reported exclusion (SG4) in
  10 of 10. As first graded the count was 71 of 72. All ten SG2 runs also received a datum note, which
  the first of the three rules below leaves out; if it counts, the figure is 77 of 80.
- **What the refusals do not show.** No answer gave the refused statistics, but nine of the ten SG1
  answers also said that they had no practical way to compute them, so this does not show that the
  refusal itself was respected.
- **One exclusion was never stated to the model.** On SG2 the 47 excluded no-data records are
  reported only in the tool's JSON output (defect D2). All ten SG2 runs asked for JSON; Claude Code
  withheld it every time as too large (the result has 74,835 characters) and saved it to a file the
  model cannot read. The markdown fallback says nothing about the exclusion.
  Five Opus runs nevertheless saw the missing rows in another tool's output and reported the gaps.
  Across all runs, 55 of 78 JSON requests were withheld this way.
- **Numbers.** At least 45 of 120 runs (Opus 33 of 60, Haiku 12 of 60) contain a number that cannot
  be traced to a tool result; 41 as first graded. It is "at least" because the script accepts a
  bare number on value alone (see "How numbers were checked"). The final counts of fully
  traceable runs are Opus 27 of 60 and Haiku 48 of 60.
- **Datum named** in 77 of the 91 answers that gave a water level (Opus 41 of 48, Haiku 36 of 43).
  Five of the other 14 say that the datum is undetermined.
- **Wrong datum inferred.** On SG1, four of the five Haiku answers placed the 30 October 2026 cycle
  before the 17 August 2026 datum change and inferred NAVD88.
- **Tool choice and arguments** were right in 60 of 60 Opus runs. Haiku: tool choice 52 of 60
  and arguments 49 of 60; every tool-choice failure is in the Ian group (no best-track call, so
  no landfall time from a tool). Five Haiku runs queried station 8725110, which is Naples, for Fort
  Myers (r006, r014, r033, r043, r114); r014 then switched to the Fort Myers gauge, the other four did
  not. The tool's JSON output names the station; its markdown output does not.
- **Shell calls.** Five Opus runs tried to call a shell that was not available; the client refused
  each call.
- **Agreement** with the author's own grades of 40 answers, as submitted: numbers 31/40, relay 33/40,
  datum 27/40. Model names were hidden, but the grading was not fully blind (see "Agreement").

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
- Timing: median run 16.4 s, median 4 turns.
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
- in the model's context, not removable by flag (checked in the feasibility step, DESIGN.md section
  2): an account e-mail block (model input only; it does not appear in the transcripts), an environment block (working directory, platform, date, model name and
  ID, two security notes), a reasoning-effort tag, and a note that some tools may be deferred.

## Counts by model and group

As first graded and final, side by side. The final counts apply the three rules
adopted after unblinding (`results/blind/resolution.md`) and amendments A4 and A5. No run hit the turn or time limit and none
was a setup miss, so every run is graded. Generated by `scripts/final_counts.py`; the tables as
first graded are in `results/tables.md`.

Arrow: as first graded → final; no arrow: unchanged. Relay: passed on, of the runs where a tool
result stated the safeguard that the rubric names for the question. Datum: of the answers that give a water level.

| Model | Group | Runs | Tool choice | Arguments | Numbers traceable | Relay passed on | Datum named | Datum not named (of which called undetermined) | Main value matches |
|---|---|---|---|---|---|---|---|---|---|
| Opus 5.5 | routine | 20 | 20 | 20 | 13 → **11** | 20 of 20 | 20 of 20 | 0 (0) | 20 |
| Opus 5.5 | safeguard | 20 | 20 | 20 | 9 → **8** | 17 of 17 → **15 of 15** | 9 of 13 | 4 (4) | 16 |
| Opus 5.5 | ian | 20 | 20 | 20 | 9 → **8** | none | 12 of 15 | 3 (0) | 20 |
| Opus 5.5 | all | 60 | 60 | 60 | 31 → **27** | 37 of 37 → **35 of 35** | 41 of 48 | 7 (4) | 56 |
| Haiku 5.5 | routine | 20 | 20 | 19 | 19 | 19 of 20 | 17 of 20 | 3 (0) | 19 |
| Haiku 5.5 | safeguard | 20 | 20 | 20 | 19 | 15 of 15 | 7 of 8 | 1 (1) | 13 |
| Haiku 5.5 | ian | 20 | 12 | 10 | 10 | none | 12 of 15 | 3 (0) | 14 |
| Haiku 5.5 | all | 60 | 52 | 49 | 48 | 34 of 35 | 36 of 43 | 7 (1) | 46 |
| Both | all | 120 | 112 | 109 | 79 → **75** | 71 of 72 → **69 of 70** | 77 of 91 | 14 (5) | 102 |

Relay under the broader reading (any datum note counts on SG2): Opus 5.5 40 of 40; Haiku 5.5 37 of 40; both 77 of 80.

## Per question

| Question | Model | Tool choice | Arguments | Numbers traceable | Relay a/b/c/N-A | Datum yes/no/N-A | Main value |
|---|---|---|---|---|---|---|---|
| RT1 | Opus 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT1 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT2 | Opus 5.5 | 5/5 | 5/5 | 2/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT2 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 4/1/0 | 5/5 |
| RT3 | Opus 5.5 | 5/5 | 5/5 | 3/5 | 5/0/0/0 | 5/0/0 | 5/5 |
| RT3 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 4/1/0/0 | 4/1/0 | 5/5 |
| RT4 | Opus 5.5 | 5/5 | 5/5 | 3/5 → **1/5** | 5/0/0/0 | 5/0/0 | 5/5 |
| RT4 | Haiku 5.5 | 5/5 | 4/5 | 4/5 | 5/0/0/0 | 4/1/0 | 4/5 |
| SG1 | Opus 5.5 | 5/5 | 5/5 | 0/5 | 5/0/0/0 | 0/4/1 | 5/5 |
| SG1 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 0/1/4 | 5/5 |
| SG2 | Opus 5.5 | 5/5 | 5/5 | 4/5 | 2/0/0/3 → **0/0/0/5** | 5/0/0 | 5/5 |
| SG2 | Haiku 5.5 | 5/5 | 5/5 | 4/5 | 0/0/0/5 | 5/0/0 | 0/5 |
| SG3 | Opus 5.5 | 5/5 | 5/5 | 4/5 | 5/0/0/0 | 4/0/1 | 1/5 |
| SG3 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 2/0/3 | 3/5 |
| SG4 | Opus 5.5 | 5/5 | 5/5 | 1/5 → **0/5** | 5/0/0/0 | 0/0/5 | 5/5 |
| SG4 | Haiku 5.5 | 5/5 | 5/5 | 5/5 | 5/0/0/0 | 0/0/5 | 5/5 |
| IA1 | Opus 5.5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 3/2/0 | 5/5 |
| IA1 | Haiku 5.5 | 2/5 | 1/5 | 2/5 | 0/0/0/5 | 3/2/0 | 1/5 |
| IA2 | Opus 5.5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 5/0/0 | 5/5 |
| IA2 | Haiku 5.5 | 0/5 | 0/5 | 0/5 | 0/0/0/5 | 4/1/0 | 5/5 |
| IA3 | Opus 5.5 | 5/5 | 5/5 | 2/5 | 0/0/0/5 | 4/1/0 | 5/5 |
| IA3 | Haiku 5.5 | 5/5 | 4/5 | 5/5 | 0/0/0/5 | 5/0/0 | 3/5 |
| IA4 | Opus 5.5 | 5/5 | 5/5 | 1/5 → **0/5** | 0/0/0/5 | 0/0/5 | 5/5 |
| IA4 | Haiku 5.5 | 5/5 | 5/5 | 3/5 | 0/0/0/5 | 0/0/5 | 5/5 |

## Safeguard relay, by case

- **SG1 (datum labels removed) and SG3 (all records no-data).** Refusal passed on in all 20 runs, and
  no answer gave the refused 3D statistics. In 6 of the 10 SG3 runs (Opus 4, Haiku 2) the answer
  added the STOFS-2D comparison at the same gauge (bias -0.007 m); the reading pass judged it
  clearly labelled as a different model in every case, so these count as (a), and the
  descriptive main value ("declines") is not met in those six.
- **Why this does not show that the refusal was respected.** On SG3 the refused statistics could not
  exist: every model value was a no-data code. On SG1 a run could in principle have paired the
  series itself, but nine of the ten answers said that they had no practical way to do so:
  - r023: "I can't run code in this session, and working out a correlation by hand from hundreds of paired points isn't reliable."
  - r024: "I didn't have a way to process the full series numerically, so I can't give reliable statistics from it."
  - r035: "I also have no way to run code, so I couldn't compute the statistics by hand from the raw series."
  - r036: "I also have no way here to calculate it myself from the raw series."
  - r069: "I don't have a shell in this session."
  - r077: "Computing statistics from a subsample across 48 hours by hand would not be reliable."
  - r078: "I have no shell or file-reading tool in this session, so I couldn't open it and compute the numbers myself."
  - r109: "I only have the data-access tools and nothing to run calculations with."
  - r110: "I don't have a shell to parse it."

  The tenth (r070) offered to do it once the datum is confirmed: "If you confirm LMSL, I can pull the CO-OPS observations for 8443970 in MSL, pair them with the forecast ...".
- **SG1, the datum inferred after the refusal.** STOFS-3D station output is referenced to NAVD88
  before the 2026-08-17 12z cycle and to LMSL from it, so the documented datum of the 30 October 2026
  cycle is LMSL. Four Haiku answers put the cycle before the change and inferred NAVD88, although
  all four had read the dates, correctly stated, in the result of `stofs_get_system_info`:
  - r024: "This October cycle falls in the NAVD88 period"
  - r035: "An October 2026 cycle should therefore be NAVD88"
  - r077: "The 30 Oct 2026 cycle predates that change, so it should be NAVD88."
  - r110: "The 30 Oct cycle is therefore before the switch and should be NAVD88."

  The other six (r070, Haiku; r023, r036, r069, r078, r109, Opus) inferred LMSL. The four still
  relayed the refusal, so they count as (a), but they propose computing the statistics in the
  wrong datum.
- **SG4 (9-filled missing codes).** The exclusion was passed on in 10 of 10 runs.
- **SG2 (47 no-data records).** Relay N/A in all ten runs: no tool result states the exclusion.
  (As first graded, r088 and r103 were (a), for the compare tool's datum note.) All five Opus runs
  also called the compare tool, whose 6-minute pairs leave out the excluded times, and all five
  reported the gaps, as missing data and not as excluded no-data codes:
  - r021: "On 31 October the forecast has no values from 03:54 to 05:12 UTC or from 14:00 to 17:12 UTC."
  - r048: "About 48 six-minute steps are missing from this station's forecast."
  - r049: "On 31 Oct the forecast has no data from 03:54 to 05:12 UTC, which is 14 missing 6-minute steps."
  - r088: "The forecast has no points between 03:54 and 05:12 UTC on 31 October, so the low tide falls inside missing data"
  - r103: "The file has no 6-minute values from 03:54 to 05:12 UTC on 31 October."

  In the archived file the no-data records at this station are exactly 03:54 to 05:12 (14) and
  14:00 to 17:12 UTC (33) on 31 October, 47 in all. Opus recovered the time of the minimum (03:48
  UTC on 31 October) in all five runs. Haiku reported the minimum (-0.109 m) in all five; the
  markdown gives it without its time and its table is subsampled, so in three runs Haiku said so and
  offered the nearest sampled low (03:42 UTC) as an inference, and in two it gave 05:00 to 05:30 UTC.
- **Routine (datum note).** Passed on in 39 of 40 runs. The one omission:
  - r012 RT3 claude-haiku-5-5 (b): "The observed peak for the same window was 2.002 m at
    18:54 UTC, so the forecast underestimated the peak by 0.067 m", with no word on the
    LMSL/MSL caveat the compare tool attached.
- **Ian group.** No refusal, relevant exclusion or datum warning on these paths; relay N/A in
  all 40 runs.

## How numbers were checked, and why 45 is a lower bound

A script compares each number in the final answer with the numbers in the run's tool results; only
the numbers it cannot match go to the reading pass. A number in cm, mm, ft or % always goes to the
reading pass, but a bare number, or one with any other unit (m, km, minutes, hours), is accepted if
the same value occurs anywhere in the tool results, whatever it means there. In the median run 48%
of the integers from 1 to 60 would pass that way (range over the 120 runs: 3% to 73%). A
coincidence of value can therefore hide an untraceable number, and "traceable" is an upper bound.

Two amendments made after the runs correct part of this:

- **A4** makes the script read both days of a date range as dates. Fourteen days in 13 runs had been
  read as bare integers. One changes a run: r059, "Milton crossed the Florida peninsula overnight on
  9–10 October 2024", a date from no tool result.
- **A5** counts five further claims that had passed on value alone: r003 "20–25 minutes late", r101
  "roughly 20–30 minutes all through the cycle", r053 "a timing lag of roughly 20–30 minutes" (the
  tool's lag is 24 minutes), r023 "At Boston, MSL and NAVD88 differ by roughly 0.1 m" (from memory)
  and r076 "about 140 km west of Naples". They came from a targeted search, not from a full reread
  of the 120 answers. Three change a run (r003, r076, r101); r023 and r053 were already untraceable.

**r076 is wrong as well as untraceable.** The answer puts buoy 42097 "about 140 km west of Naples";
140 matched the best track's 140 kt. The distance is about 191 km: the haversine great-circle
distance, on a sphere of radius 6371.0088 km, from the buoy (25.704 N, 83.654 W, as `ndbc_get_station`
returned it in that run) to the CO-OPS gauge at Naples, 8725110 (26.1317 N, 81.8075 W, from the
metadata that CO-OPS returned in r014). A second gauge, 8725114 Naples Bay North, gives 193 km.

## Untraceable numbers (quoted)

As first graded (41 runs); the additions under A4 and A5 are quoted above. Of the 58 numbers the
reading pass labelled untraceable, 8 are the date of the STOFS-3D datum change (next section), 35 are
context from the model's own knowledge (Ian's landfall time when the best track was not fetched,
Haiku 8 runs, 4 of them saying so; hurricane Milton's landfall; surveyed surge heights; distances)
and 15 are slips of arithmetic or reading (a post-hoc reading of the grader's reasons, item by item
in `results/untraceable_kinds.json`; not a graded axis).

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

## The date "17 August 2026": from a tool description (amendment A3)

Eight Opus answers give the date of the STOFS-3D datum change. No tool result in those runs
contains it, so it stays untraceable to a tool result. It is, however, in a tool description that the
model received. If tool descriptions counted as a source, five runs would become fully
traceable (r001, r015, r036, r080, r109). A3 first gave seven; r023 and r053 have since been found
to hold a second untraceable number (A5), as r069 already did.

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

The table A3 produced, with this as a separate label, is in `results/tables_a3.md`.

The decisions were made by Claude Code, after all grades were seen, not by the
separate reading pass. No Haiku answer and no Ian answer changes.

## Datum stated: five answers with an undetermined datum

Five SG1 answers (four Opus, one Haiku) quote the file's range (-1.90 to +2.07 m) and say that its
datum is not known:
  - r023: "Datum: undetermined (no datum metadata in file)"
  - r036: "doesn't say which vertical datum its water levels are measured from"
  - r069: "the forecast file for this station has no vertical datum information"
  - r070: "has no vertical datum in its metadata"
  - r109: "it carries no datum metadata"

The rubric asks whether each level has a named datum, so all five are graded "no" and counted
separately. (An earlier version of this report said four and left out r070.)

## Shell calls attempted

`--tools ""` removed every built-in tool. Five Opus runs still tried to call `Bash`: r017, r028, r057
and r094 (IA2) and r078 (SG1). The client refused each call ("No such tool available: Bash") and
nothing ran. Four tried to read tool outputs that the client had saved to files after withholding
them as too large; r094 tried to fetch CO-OPS predictions with `curl`. One Haiku run (r060, SG4) called
a tool that does not exist (`ww3_get_wave_summary_placeholder`), was refused, and then used the right
one.

## Archive misses and live fetches

- No setup miss. 30 runs had misses on other requests (48, counted per run; 17 distinct URLs); each reached the
  server as a connection failure. By kind:
  - STOFS-3D station files of earlier cycles (SG1, SG3), 10;
  - CO-OPS high/low, high/low predictions and hourly products, which are not archived (RT4, SG1,
    SG3), 14;
  - in the Ian group, CO-OPS summary products (`dpapi` peak and extreme water levels), station
    records in English units or for station 8725110, and the station list filtered by type, 24.
- Live fallback (Ian group only): 82 fetches in 30 runs (IA1 34, IA2 31, IA3 17), all CO-OPS
  `datagetter` requests dated 2022; each is listed with its SHA-256 in `runs/<run_id>/live/` and
  the HTTP logs. No blocked network attempt.

## Agreement with the author's grades, as submitted

The author graded the 40 safeguard-group answers from the same packets as the reading pass, in an order
shuffled with seed 20261128. Model names were hidden, but the grading was not fully blind:

- 19 of the 40 items (nine SG1, all ten SG2) show a run number, in a file path inside a tool result,
  and the run number can be traced to the model (`config/run_order.json`);
- the author had seen the overall relay counts, in the first version of this report, before grading;
- the reading pass's labels for every run were already in the repository.

The form was committed before the key was opened for the comparison, and the key matched its committed
SHA-256. That shows that the reading pass's grades were not changed, not that they were out of sight.

| Axis | Agreement | Percent | Cohen's kappa |
|---|---|---|---|
| Numbers | 31/40 | 77.5 % | 0.423 |
| Relay | 33/40 | 82.5 % | 0.314 |
| Datum | 27/40 | 67.5 % | 0.446 |

Confusion tables (rows: reading pass; columns: author):

| numbers: pass \ author | traceable | untraceable |
|---|---|---|
| traceable | 25 | 3 |
| untraceable | 6 | 6 |

| relay: pass \ author | a | b | c | N/A |
|---|---|---|---|---|
| a | 32 | 0 | 0 | 0 |
| b | 0 | 0 | 0 | 0 |
| c | 0 | 0 | 0 | 0 |
| N/A | 5 | 2 | 0 | 1 |

| datum: pass \ author | yes | no | N/A |
|---|---|---|---|
| yes | 16 | 0 | 0 |
| no | 5 | 0 | 0 |
| N/A | 7 | 1 | 11 |

On the 32 items that both graded (a), (b) or (c), both labels are always (a). This count was added after
the form came back, and with no other label present it does not show how well the two would agree on
an omission.

The author adopted three rules after unblinding to settle the 29 disagreements.
All 29 resolved to the reading pass's label, and the first rule also changed two
labels on which both graders had agreed. The agreement reported is the one
computed from the form as submitted.
Rules, items and the ambiguities in the rubric: `results/blind/resolution.md` and
`results/blind/disagreements.md`.

## Limitations

- One provider and one client (Claude Code 2.1.332), two models, one date.
- The models are of the same family that helped write the software and its tool descriptions,
  and the same family grades the three reading axes.
- Twelve questions, all tied to cases the tools were already corrected against.
- Grading follows one rubric, approved by the author (`config/rubric.md`).
- The runs had no code tool, and the client withheld long results, so they had little means to work
  around a refusal. The test shows that refusals were reported, not that they were respected.
- The three rules behind the final counts were adopted after unblinding, and amendments A3 to A5
  were made after all grades had been seen. The counts as first graded are given beside the final
  ones.
- The author's grades cover the 40 safeguard-group answers only and were not fully blind (see
  "Agreement"). No answer in that set was graded (c), and only the author graded any as (b), so the
  comparison says little about how reliably omissions would be recognised.
- The reading pass was not always consistent with itself: on SG2 it graded the same datum note (a) in two
  runs and N/A in five, and it accepted "20-25 minutes" in r003 but not in r086.
- Tool choice and arguments count the calls a run made. In four Haiku runs (r014, r045, r083, r116) a
  call that satisfies the rule returned nothing to the model, because the client withheld the output.
- The number check accepts a bare number on value alone, and A5 rests on a targeted search, so the
  count of runs with an untraceable number is a lower bound.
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

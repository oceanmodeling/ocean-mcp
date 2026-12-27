# Amendments to DESIGN.md

Each entry gives its time (UTC), its reason, and whether it was made before or after any run
output was seen.

## A1. A transient error response removed from the supp2026 archive (2026-11-27, before any run)

While `scripts/record_archives.py` recorded supp2026, CO-OPS answered one request
(`mdapi/prod/webapi/stations/8571421.json?units=metric&expand=details,datums`, entry e0016) with
504 Gateway Time-out; coops-mcp's own retry of the same request one second later got 200 (entry
e0017). The WP1 archive loader keeps the first entry for a request, so replay would have served
the 504. Entry e0016 and its body were removed from the index; the removal, the URL and the
body's SHA-256 are recorded in `data/archive/supp2026/record_calls.json` (`dropped_entries`).
Repeated identical requests with identical bodies (station catalogues, recorded once per call
that made them) were left as recorded. No model run had started.

## A2. RT4's accepted-arguments rule re-encoded to match DESIGN.md (2026-11-27, during the runs)

DESIGN.md section 4 accepts for RT4 either the compare tool (window starting at or after the
cycle time and containing 18:54 and 19:18) or the station forecast together with MSL
observations. `config/questions.json` encoded this as the compare call AND an alternative
between the station forecast and the observations, which would have failed every run that used
the compare tool alone. The encoding was corrected to "compare OR (station forecast AND
observations)", as DESIGN.md states. The rule itself is unchanged. Found while checking the
script grader on the first 35 completed runs; no reading-pass grade had been produced except
one pipeline test (r001, SG3), and no run was repeated.

The same check corrected two grader bugs that are implementation, not rules: the setup-miss
test compared whole-second launcher times with a 1-second margin, which attributed misses made
by a later call to a reference call (r029); it now requires the miss's second to overlap the
call's interval. And a date written as "30 Oct 12 UTC" was also read as 12 October.

## A3. A third Numbers label, "from tool descriptions" (2026-11-27, after all runs and grades were seen)

Requested by the author after the report. The reading pass saw each run's tool calls and
results but not the tool definitions the model received (tool names, descriptions and input
schemas), because the `system/init` event records only the tool names. Those definitions were
the same in every run (same five wheels); they were reproduced by script, with no model, from the
run environment (`results/tool_definitions.json`: each server's `tools/list` as started in the
runs; the 42 names equal the init event's tool list).

`scripts/amend_a3.py` searched the definitions for every number the reading pass graded U (dates
in their written forms, clock times, values at the answer's rounding). Thirteen literal matches
were found and each was read (`config/a3_decisions.json`): eight are the same fact (the
`stofs_compare_with_observations` description states that STOFS-3D station output "changed from
NAVD88 to LMSL at the 2026-08-17 12z v3.1 cycle", which eight Opus answers repeat as "17 Aug
2026"); five are coincidences of value and stay U. A U number whose fact the definitions state
is relabelled D, "from tool descriptions". Run grade: traceable (all T or C), from tool
descriptions (no U left, at least one D), untraceable (at least one U left).

The decisions were made by the author's assistant, not by the separate reading pass. The
original grades are unchanged; `REPORT.md` gives both counts. Seven of the 41 untraceable runs
change (all Opus); r069 has a second U number and stays untraceable.

## A4. Both days of a date range (2026-12-26, after all runs and grades were seen)

Requested by the author when resolving the blind-grading disagreements. For a date range that names
the month once, `grade_script.extract` read only one day as a date (the second in "9-11 October",
the first in "Sept 28-29") and the other as a bare integer, which passed if that value occurred
anywhere in the run's tool results. The corrected extraction (`extract(..., ranges=True)`) reads
both days as dates and does not treat "12:06 to 1 Nov" (a time, then a date) as a range.

The original extraction stays the default: it generated the packets that the reading pass and the
author graded, so the original grades and packets must stay reproducible. `scripts/amend_a4.py`
reruns the corrected check on all 120 runs. Fourteen ranges in 13 runs each had one unread day:
five are in a tool result, seven are suggested follow-up windows (not a data claim under the
author's rule 2) and two are untraceable (r041, already untraceable; r059, which changes from
traceable to untraceable). Labels: `config/a4_decisions.json`, proposed by the author's assistant and
approved by the author on 2026-12-27. Result: `results/a4_date_ranges.md`.

## A5. Five numbers that passed on value alone (2026-12-27, after all runs and grades were seen)

The script accepts a number without a parsed unit if the value occurs anywhere in the run's tool
results; in the median run 48% of the integers from 1 to 60 would pass that way. Five claims that had
passed like this are counted as untraceable under the author's rule 2: r003, r101 and r053 (lags of
"20-25" and "20-30" minutes where the tool gives 24), r023 (the MSL to NAVD88 offset at Boston, from
memory) and r076 (buoy 42097 "about 140 km west of Naples", which is also wrong: about 191 km). Three
change a run from traceable to untraceable (r003, r076, r101). They came from a targeted search, not
from a full reread of the 120 answers, so the number of runs with an untraceable number is a lower
bound. The claims were found and their labels proposed by the author's assistant; the author
approved them on 2026-12-27. `config/a5_decisions.json`, `scripts/amend_a5.py`,
`results/a5_value_only.md`.

## Reporting after A4, A5 and the resolution of the blind grades (2026-12-27)

`results/counts.json` and `results/tables.md` stay as first graded. The final counts, beside the first
ones, are in `results/final_tables.md` (`scripts/final_counts.py`): every number traceable, Opus 31 to
27 and Haiku 48 to 48 of 60; relay 71 of 72 to 69 of 70; datum unchanged at 77 of 91. A3's label "from
tool descriptions" is reported as a note: those dates stay untraceable to a tool result.

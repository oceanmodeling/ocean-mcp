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

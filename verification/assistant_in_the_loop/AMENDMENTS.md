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

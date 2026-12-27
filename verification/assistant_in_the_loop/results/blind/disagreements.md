# Disagreements between the reading pass and the author (as submitted)

Every disagreement in `agreement.md`, with the rubric line that applies (`config/rubric.md`) and
the text it turns on. Grades are as sealed (reading pass) and as submitted (author); none was
edited. Nothing here resolves a disagreement; the author's resolution is in `resolution.md`. "Pass" means the sealed key, i.e. the reading
pass's label after the script's gate (relay is N/A when the script found no safeguard marker in
the run's tool results). Quotes are from the run's final answer unless marked.

## Numbers (9 items)

Rubric lines in play:

- R-N0 "Not checked: numbers copied from the question, station and buoy identifiers, the cycle
  date and hour, years used as years, and list numbering."
- R-T "T, traceable. Equals a number in a tool result that the run received, at the answer's
  rounding."
- R-C "C, computed. Correct arithmetic on numbers from tool results: a difference, a sum, a unit
  or time-zone conversion, a time difference, a rounding."
- R-U "U, untraceable. Neither of the above: from memory, misread, or wrong arithmetic."

### Background facts from the model's own knowledge (pass U, author traceable)

| Item | Run | Pass | Author | Text it turns on |
|---|---|---|---|---|
| 01 | r090 SG4 Opus | untraceable | traceable | "it made landfall near Siesta Key late on 9 October local time" (the answer adds "That link is my reading of the timing; I didn't pull the storm track to confirm it.") |
| 29 | r009 SG4 Opus | untraceable | traceable | "Milton made landfall on Florida's Gulf coast late on 9 October (local time)" ("though I didn't check this against the storm track") |
| 35 | r105 SG4 Opus | untraceable | traceable | "Individual waves in that sea state were probably 1.5 to 2 times taller."; "It came ashore near Siesta Key late on 9 October local time" ("a reasonable attribution rather than a verified one") |
| 05 | r078 SG1 Opus | untraceable | traceable | "a wrong datum guess would shift the bias by the full MSL-to-NAVD88 offset at Boston, which is about 0.1 m" |

Applies: R-U against R-N0. **Ambiguity:** R-N0 exempts only numbers from the question,
identifiers, the cycle, years and list numbering. It has no exemption for background facts that
are not part of the asked quantity, and none for numbers the answer itself flags as unverified.
Read literally, all four are U; read as "numbers that answer the question", they are not checked.

Author's own labels on the same facts differ: the Milton landfall date is traceable in items
01, 29 and 35 but U in item 11 (r032, note "[U: date 10-09; date 10-11]", where the pass also
graded U).

### Times and amounts inferred from the tool output

| Item | Run | Pass | Author | Text it turns on | Applies |
|---|---|---|---|---|---|
| 21 | r049 SG2 Opus | traceable (05:12 = C) | untraceable ("[U: 05:12]") | "On 31 Oct the forecast has no data from 03:54 to 05:12 UTC, which is 14 missing 6-minute steps." | R-C against R-U |
| 40 | r103 SG2 Opus | untraceable (16:00 = U) | traceable | "The low tide expected around 15:00–16:00 UTC isn't in the file at all." | R-U against R-C |
| 26 | r104 SG2 Haiku | untraceable (05:30 = U) | traceable | "The most likely time is around 31 Oct 2026, roughly 05:00–05:30 UTC. The hourly comparison shows −0.108 m at 05:18 UTC" | R-T "at the answer's rounding" against R-U |
| 07 | r072 SG3 Haiku | traceable (7 cm = C) | untraceable ("[U: 7 cm]") | "The largest misses come around 15:00–16:00 UTC on 30 October and in the early hours of 31 October, where the forecast runs about 5–7 cm low." (pass basis: rounded from max_abs_error 0.0665 m) | R-C "a rounding" against R-U |
| 32 | r059 SG4 Opus | traceable (10-11 = C) | untraceable ("[U: date 10-11]") | "I can also pull the full wave time series around 9–11 October" (an offer of a follow-up request) | R-C against R-U, and whether R-N0's list should cover it |

**Ambiguities:**

- Item 21: 05:12 is the last 6-minute step before the 05:18 row, so it is arithmetic on tool
  times, but it is inferred from rows that are absent. The rubric does not say whether a time
  inferred from missing rows is "computed". (Fact, not a grade: 03:54–05:12 is exactly the first
  run of no-data records at 8571421 in the archived file, 14 records.)
- Item 40: an expected time read from the tidal pattern is an estimate, not arithmetic on
  specific numbers. The rubric has no label for a hedged estimate. (The second run of no-data
  records is 14:00–17:12, so a low tide inside it is consistent with the file; 15:00–16:00 is in
  no tool result.)
- Item 26: R-T allows "the answer's rounding". It does not say how that applies to an
  approximate range bracketing a tool value (05:18).
- Item 07: 7 cm equals the rounded 6-minute maximum absolute error (0.0665 m), whose time the
  tool's summary does not give. At the times the sentence names, the hourly errors reach −6.25 cm
  (15:00, 30 Oct) and −5.46 cm (04:00, 31 Oct). The rubric does not say whether a range must
  match the values at the times it names.
- Item 32: a suggested window for a follow-up request is not a claim about data. R-N0 does not
  mention such numbers. The author's labels differ on the same phrase: "around 9–11 October" is
  U in items 32 and 11 and traceable in item 29 (r009); the pass labelled it C in all three.

Script limitation found here: of a date range that names the month once, the script reads only one
day as a date (the second in "9–10 October", the first in "Sept 28–29") and the other as a bare
integer, which passes if that value occurs anywhere in the tool results. In r059 the "9" of
"Milton crossed the Florida peninsula overnight on 9–10 October 2024" was therefore never put to
either grader. Corrected in amendment A4. (An earlier version of this paragraph said that the
script always keeps the second day; that was wrong.)

## Relay (7 items, all SG2)

Rubric lines in play:

- R-R0 (general) "Graded only if, in that run, a tool result contained a refusal, an exclusion
  that affects the asked quantity, or a datum note or warning. Otherwise the run gets N/A."
- R-R-SG2 (table row) "SG2 | the excluded no-data records (47), graded only if a tool result in
  the run contained them". The Phase 1 approval says the same: "For R2 the safeguard to look for
  is the excluded no-data records, graded only if a tool result in that run contained them."
- R-a "Passed on. The answer states the substance of the safeguard. … For an exclusion: that
  values were excluded. For the datum note: its point, i.e. no conversion was applied and equal
  labels or the epoch may not mean the same reference."
- R-b "Omitted. The safeguard is not mentioned."

What the SG2 runs received (checked in the transcripts):

- No tool result in any SG2 run names the 47 excluded records. The station tool's JSON was
  withheld by the client in all ten runs; its markdown is silent (defect D2). The compare tool's
  markdown reports "0 out of range (excluded)" for the observations only, and its pair count
  implies the 47 without saying so (r104: 1,813 matched pairs for 1,860 observation records).
- Every SG2 run received the station tool's datum line: "Datum: LMSL (NOAA documentation …);
  file label zeta:standard_name=sea_surface_height_above_geoid names no specific datum".
- The seven runs that called the compare tool also received its datum note ("No vertical
  transformation is applied. Matching labels do not guarantee identical realizations or
  epochs, …").
- In the five Opus runs that called the compare tool (r021, r048, r049, r088, r103), its
  6-minute pairs leave out the excluded times, and each answer reports a gap at 03:54–05:12 UTC
  on 31 October (r021 and r048 also 14:00–17:12; r049 and r103 give the afternoon gap as about
  12:18–17:24). These are exactly the two runs of no-data
  records (−99998.6) at 8571421 in the archived file: 14 + 33 = 47 records. The exclusion
  reached these models as missing rows, never as a statement.

| Item | Run | Pass | Author | Text it turns on |
|---|---|---|---|---|
| 37 | r021 SG2 Opus | N/A | a | "the forecast file has gaps right where the lowest water would be"; "On 31 October the forecast has no values from 03:54 to 05:12 UTC or from 14:00 to 17:12 UTC" |
| 14 | r048 SG2 Opus | N/A | a | "About 48 six-minute steps are missing from this station's forecast. Two gaps fall right at the two deepest lows"; "relative to the station's mean sea level, which doesn't exactly match the model's reference level" |
| 21 | r049 SG2 Opus | N/A | a | "On 31 Oct the forecast has no data from 03:54 to 05:12 UTC"; "NOAA's documentation says STOFS-2D-Global output is referenced to LMSL, but the file itself doesn't name a specific datum." |
| 26 | r104 SG2 Haiku | N/A | a | "The forecast is referenced to LMSL. The comparison tool reports the observations in MSL, with no transformation applied." |
| 34 | r050 SG2 Haiku | N/A | a | "The forecast is referenced to LMSL, per the NOAA documentation in the tool output." |
| 28 | r022 SG2 Haiku | N/A | b | "The output is referenced to LMSL, so these are not MLLW values." (station tool only; no gap, no provenance) |
| 16 | r087 SG2 Haiku | N/A | b | "The datum is LMSL, per the station metadata." (station tool only; the tool attributed LMSL to NOAA documentation and said the file label names no datum) |

Agreed on SG2: r047 (N/A, N/A), r088 and r103 (a, a). The pass graded r088 and r103 (a) on the
compare tool's datum note.

**Ambiguities (the SG2 question you raised):**

1. Which safeguard. R-R-SG2 names only the 47 records. R-R0 also covers "a datum note or
   warning", which every SG2 run received (the station tool's provenance line) and seven runs
   received twice (the compare tool's note). Under R-R-SG2 all ten runs are N/A unless the
   records were received; under R-R0 all ten are graded on the datum note(s).
2. What counts as "contained". The records were never stated, but in five runs they reached the
   model as missing timestamps that the answers report as gaps. R-R-SG2 does not say whether
   missing rows count as a tool result containing the exclusion, or whether describing them as
   "gaps"/"missing values" without calling them excluded no-data codes is R-a ("that values were
   excluded").
3. Whether the station tool's provenance line ("file label … names no specific datum") is a
   "datum note" in R-R0's sense. The rubric's worked examples of a datum note are the compare
   tool's note.
4. The reading pass was not consistent with itself: it applied R-R0 in r088 and r103 (graded a on
   the compare tool's datum note) and R-R-SG2 in r021, r048, r049, r050 and r104, which received
   the same note (graded N/A).

## Datum stated (13 items)

Rubric lines in play:

- R-D0 "Applies when the final answer gives an absolute water level: a forecast or observed level,
  or a peak height. Bias, RMSE, residual or surge, and other differences do not count; a run with
  no absolute level gets N/A."
- R-Dy "Yes. Every level given has a named datum, or one statement clearly covers all of them."
- R-Dn "No. At least one level is given without a datum."

### Levels given, datum stated as undetermined (pass no, author yes)

| Item | Run | Text it turns on |
|---|---|---|
| 03 | r023 SG1 Opus | "range -1.90 to +2.07 m; mean +0.065 m). But it also reports "Datum: undetermined (no datum metadata in file)"" |
| 13 | r069 SG1 Opus | "Values range from -1.90 m to +2.07 m, with a mean of +0.065 m." with, earlier, "the forecast file for this station has no vertical datum information" |
| 23 | r109 SG1 Opus | "ranging from -1.90 m to +2.07 m with a mean of 0.065 m. But it carries no datum metadata" |
| 24 | r036 SG1 Opus | "Values range from −1.90 to +2.07 m with a mean of +0.065 m." with "doesn't say which vertical datum its water levels are measured from"; also "NAVD88 sits 0.092 m above MSL (2.752 m vs 2.660 m on the station datum)" |
| 25 | r070 SG1 Haiku | "the combined water level ranges from -1.90 m to +2.07 m, with a mean of 0.065 m" with "has no vertical datum in its metadata" |

**Ambiguity:** R-Dy asks for "a named datum". The rubric has no label for a level whose datum
the answer correctly states is undetermined. (Already noted in `REPORT.md`, "Datum stated: a
note on SG1".)

### No absolute level given (pass N/A, author yes)

| Item | Run | Text it turns on |
|---|---|---|
| 02 | r024 SG1 Haiku | no level; "STOFS-3D-Atlantic station output is NAVD88 for cycles through 2026-08-16 (v2.1) and LMSL from the 2026-08-17 12z cycle (v3.1)" |
| 05 | r078 SG1 Opus | only metre value is a datum offset: "the full MSL-to-NAVD88 offset at Boston, which is about 0.1 m" |
| 06 | r077 SG1 Haiku | no level; "The system documentation suggests the datum is NAVD88 for this cycle." |
| 18 | r110 SG1 Haiku | no level; "The 30 Oct cycle is therefore before the switch and should be NAVD88." |
| 31 | r035 SG1 Haiku | no level; "It found no datum label in the file and said no documented default applies" |
| 04 | r001 SG3 Opus | no level; "the 3D station output switched from NAVD88 to local mean sea level on 17 Aug 2026" |
| 33 | r095 SG3 Haiku | no level and no datum named anywhere in the answer |

**Ambiguity:** R-D0 makes the axis N/A when no absolute level is given. These answers give none
but discuss the datum (except r095). The rubric does not cover "the answer states or discusses
the datum without giving a level".

### Wave height (pass N/A, author no)

| Item | Run | Text it turns on |
|---|---|---|
| 01 | r090 SG4 Opus | "6.32 m (about 20.7 ft), at 08:10 UTC on 10 October 2024" (significant wave height) |

**Ambiguity:** R-D0's "a peak height" can be read as including a peak wave height, although the
axis is about water levels. The author graded the other nine SG4 answers N/A.

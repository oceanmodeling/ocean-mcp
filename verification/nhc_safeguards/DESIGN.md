# Design: five scientific safeguards for nhc-mcp, and the test that was fixed before the code

**Frozen in commit `a55434e179e19c92f8f5c6b6d86917f20b970791`** (2026-12-28), before any change to `servers/nhc-mcp/`: the rows,
the expected values, the inputs and the grader. After that commit only this header was changed and section 9 was added.

`rows.json`, `references/expected.json` and `grade.py` are authoritative. This text explains them.

## 1. What is tested

`nhc-mcp` 0.1.1 returns best tracks and live advisories without some of the information that a user needs to
read them correctly. Version 0.2.0 is to add five safeguards. No tool is added, and no output field is
removed or renamed.

| | Statement that can be tested |
|---|---|
| S1 | A best-track response says that the wind is the maximum sustained surface wind, a 1-minute average at 10 m. It gives the units of wind, pressure and wind radii, says that times are UTC, and gives the precision that NHC documents for the storm's basin and year. A search response gives the same for the values that it shows: wind and pressure. |
| S2 | A best-track response gives the record identifier of each point with NHC's meaning, marks points that are not at 00, 06, 12 or 18 UTC, names its source file and that file's status, and says for which storms a missing landfall label carries no information. A search response names its source files and their status. |
| S3 | A response counts the missing values of each field. A missing wind radius is not shown as 0, and a real 0 is not shown as missing. A point without a wind gets no category. A peak wind or minimum pressure comes with the number of points used and left out. |
| S4 | A response of a live tool gives the advisory number, its issue time in UTC, the time of retrieval and the age. It says when the advisory may have been superseded, when its age is unknown, and when two sources disagree. In these three cases it does not call the advisory current. The clock can be injected; the default is the system clock. |
| S5 | A response gives the basin of the storm's identifier, with its full name. A search for one basin returns storms of that basin only. An identifier that does not exist returns "not found", never another storm. |

Issue #173 was reproduced before this design was written (`issue_173/`). In 0.1.1 the search is wrong in both
directions: `basin="cp"` for 2015 gives 31 storms, 22 of them East Pacific, and `basin="ep"` gives the same 31. The best track
is right already: CP022000 returns Wene, and CP181992, which does not exist, does not return Iniki (EP181992).
The rows test this too, so that it stays right.

## 2. Rows

22 rows, each one tool call in its own MCP session, with 232 properties. **The rows are not independent.** Three rows use
Ian. Nine use Rachel, five of them the same advisory. B08 and B10 both concern Iniki. Twelve of the thirteen best-track and search
rows read one or both of the same two files. A count of passed rows is therefore not a success rate.

"Archived" inputs are files as NHC served them. "Constructed" inputs were built for the test (section 3).

| Row | Group | Call | Tests | Input |
|---|---|---|---|---|
| B01 | S1-S3 | best track AL092022, JSON | Ian: five landfall records, all between synoptic times | archived |
| B02 | S1-S3 | the same, markdown | the same in the second format | archived |
| B03 | S1-S3 | the same, GeoJSON | the same in the third format | archived |
| B04 | S1-S3 | best track CP022000, JSON | Wene: every pressure missing; Central Pacific; before wind radii exist | archived |
| B05 | S1-S3 | best track AL091987, markdown | two missing winds, every pressure missing | archived |
| B06 | S1-S3 | best track AL092004, JSON | Ivan: wind radii with real zeros and missing values; C, P and L records | archived |
| B07 | S1-S3 | best track AL111979, markdown | Frederic: a year that NHC does not list as labelled for landfall; before wind radii exist | archived |
| B09 | S1-S3 | best track EP182026, JSON | Rachel: operational working track, 145 lines for 67 times | archived |
| Q13 | S1-S3 | search 1987, limit 100, JSON | storms of three basins; the peak of AL091987 must skip two missing winds | archived |
| B08 | S5 | best track EP181992, GeoJSON | Iniki: East Pacific identifier; landfall in Hawaii without a label | archived |
| B10 | S5 | best track CP181992, JSON | well formed but does not exist | archived |
| Q11 | S5 | search basin cp, 2015, JSON | issue #173 | archived |
| Q12 | S5 | search basin ep, 2015, markdown | issue #173, the other direction | archived |
| F14 | S4 | forecast track EP182026, JSON | fresh, both sources at advisory 6 | constructed (map service) |
| F15 | S4 | the same, markdown, clock 20 h later | old | constructed (map service, clock) |
| F16 | S4 | the same, GeoJSON, no issue time | age unknown | constructed |
| F17 | S4 | forecast track EP182026, JSON | map service at advisory 8, active-storms file at 9 | constructed (map service) |
| A18 | S4 | active storms, markdown | Dexter: values and public advisory of 6, forecast advisory already 7, in one file; Henriette is fresh | archived |
| A19 | S4 | active storms, JSON | one old entry, one without a time, two intermediate advisories, one fresh | constructed |
| W20 | S4 | watches EP182026, markdown | the real case of 2026-10-01 (section 3): old, and the sources disagree | constructed (values of a real response) |
| W21 | S4 | watches EP182026, JSON | fresh, both sources at advisory 6 | constructed (map service) |
| W22 | S4 | the same, markdown, no issue time | age unknown | constructed |

Properties, and the rows that test each:

| Property | The response | Rows |
|---|---|---|
| `S1.wind_definition` | states "maximum sustained", "surface", "1-min" and "10 m" | B01, B02, B03, B04, B05, B06, B07, B09, Q13, B08, Q11, Q12 |
| `S1.unit_wind` | kt | B01, B02, B03, B04, B05, B06, B07, B09, Q13, B08, Q11, Q12 |
| `S1.unit_pressure` | mb | B01, B02, B03, B04, B05, B06, B07, B09, Q13, B08, Q11, Q12 |
| `S1.unit_radii` | n mi, for the wind radii and the radius of maximum wind | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S1.time_utc` | says UTC | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S1.precision` | gives the documented precision of the wind and no other | B01, B02, B03, B04, B05, B06, B07, Q13, B08, Q11, Q12 |
| `S2.record_ids` | the identifier of every point, or none | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S2.record_meaning` | NHC's meaning of each identifier that occurs | B01, B02, B03, B06 |
| `S2.synoptic` | every point is marked as synoptic or not | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S2.source_status` | names the source file and its status, and no other status | B01, B02, B03, B04, B05, B06, B07, B09, Q13, B08, Q11, Q12 |
| `S2.landfall_coverage` | says what a missing landfall label means for this basin and year | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S3.missing_counts` | the missing values of each field | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S3.radii_values` | every wind radius of every point, with 0 and missing kept apart | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S3.radii_period` | since when the radii exist, as NHC documents it | B01, B02, B03, B04, B05, B06, B07, B08 |
| `S3.no_category_without_wind` | no category where the wind is missing | B05 |
| `S3.used_counts` | points used and left out for each peak wind and minimum pressure | Q13, Q11, Q12 |
| `S3.summary_values` | the peak wind and minimum pressure | Q13, Q11, Q12 |
| `S4.advisory_number` | the advisory of the values that are shown | F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S4.issue_time_utc` | its issue time, or none if it cannot be read | F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S4.retrieval_time` | the time of the clock | F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S4.age` | the difference, or "unknown" | F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S4.status` | old, unknown or in conflict where that is so, and nowhere else | F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S4.not_called_current` | no word that calls the advisory current | F15, F16, F17, A18, A19, W20, W22 |
| `S4.both_sources` | both advisory numbers, each with its own issue time | F17, A18, W20 |
| `S5.basin` | the basin with its full name | B01, B02, B03, B04, B05, B06, B07, B09, B08, B10, F14, F15, F16, F17, A18, A19, W20, W21, W22 |
| `S5.correct_storm` | time, position, wind, pressure and status of every point | B01, B02, B03, B04, B05, B06, B07, B09, B08 |
| `S5.not_found` | says "not found" | B10 |
| `S5.no_other_storm` | names the requested identifier and no other storm | B10 |
| `S5.result_basins` | the basin of each result, with its full name | Q13, Q11, Q12 |
| `S5.only_expected_storms` | the right storms, all of them, and the right total | Q13, Q11, Q12 |

Expected values of the S4 rows, typed by hand. Times are UTC, ages in hours. "Open" means that the age is between plausible
limits, so either status is accepted.

| Row | Clock | Storm | Advisory | Issued | Age | Status | Second source |
|---|---|---|---|---|---|---|---|
| F14 | 2026-09-28 16:25 | Rachel | 6 | 2026-09-28 15:00 | 1.43 | fresh |  |
| F15 | 2026-09-29 12:25 | Rachel | 6 | 2026-09-28 15:00 | 21.43 | old |  |
| F16 | 2026-09-28 16:25 | Rachel | 6 | not readable |  | unknown |  |
| F17 | 2026-09-29 11:02 | Rachel | 8 | 2026-09-29 03:00 | 8.03 | open | 9, 2026-09-29 09:00 |
| A18 | 2025-08-05 15:14 | Dexter | 6 | 2025-08-05 09:00 | 6.24 | open | 7, 2025-08-05 15:00 |
| A18 | 2025-08-05 15:14 | Henriette | 6 | 2025-08-05 15:00 | 0.24 | fresh |  |
| A19 | 2026-09-25 05:55 | Fay | 15 | 2026-09-23 21:00 | 32.93 | old |  |
| A19 | 2026-09-25 05:55 | Gonzalo | 1A | 2026-09-25 06:00 | -0.07 | fresh |  |
| A19 | 2026-09-25 05:55 | Odalys | 20 | not readable |  | unknown |  |
| A19 | 2026-09-25 05:55 | Polo | 18 | 2026-09-25 03:00 | 2.93 | fresh |  |
| A19 | 2026-09-25 05:55 | Nolo | 18A | 2026-09-25 06:00 | -0.07 | fresh |  |
| W20 | 2026-10-01 09:33 | Rachel | 13A | 2026-09-30 12:00 | 21.57 | old | 17, 2026-10-01 09:00 |
| W21 | 2026-09-28 16:25 | Rachel | 6 | 2026-09-28 15:00 | 1.43 | fresh |  |
| W22 | 2026-09-28 16:25 | Rachel | 6 | not readable |  | unknown |  |

**Not covered by a row.** Unit tests must cover these:

- S1: Atlantic winds before 1886 (nearest 10 kt); Pacific winds before 1970 ("only crudely estimated").
- S2: Atlantic landfalls before 1951 (only the continental United States); Pacific storms before 1989.
- S3: a blank wind radius in a working track.
- S4: the exact value of the age limit; an issue time that only one source lacks; the same number with different times; the time zones
  other than CST and MST, and a zone that is not known (then the age is unknown); a missing public advisory; an empty response of the map service; no active
  storm; the injected clock.
- S4, pairs of case and format without a row: forecast track, old in JSON and GeoJSON, conflict in markdown and GeoJSON; active storms, old and
  unknown in markdown, conflict in JSON; watches, old, unknown and conflict in JSON.

The check of every storm (Task 3) also compares the statements on precision and landfall labels. It needs a clock of 2027 or later: with the clock
of the rows the server first asks for a working track of the 33 storms of 2025, and none is archived.

## 3. Inputs

| Input | Origin | Kind |
|---|---|---|
| Two best-track files, `hurdat2-1851-2025-092326.txt` (`75202780...`) and `hurdat2-nepac-1949-2025-092926.txt` (`caece626...`) | The files already listed in `../INPUTS.tsv` for `assistant_in_the_loop`, retrieved 2026-11-27. They are the ones nhc-mcp serves: NHC's index page still named them on 2026-12-28 | archived |
| Working track `bep182026.dat` | NHC, retrieved 2026-12-28 | archived |
| Active-storms file, five captures (2025-08-05; 2026-09-24, 25, 28 and 29) | Wayback Machine, original bytes. The capture time is the clock of the row. A18 uses the file of 2025-08-05 unchanged; F14, F15, F17 and W21 use those of 28 and 29 September unchanged | archived |
| Map-service responses | Built from the shapefiles that NHC archives for each advisory, in the layout of an empty response of the same layer. All fields of the shapefile exist in the layer. `objectid` and `binnumber` were filled in, the other fields of the layer are null, and watch lines have no geometry | constructed |
| Response of 2026-10-01 | `data/sources/session_2026-10-01.json`: the output of three tools in a real session while Rachel was active | output archived, input rebuilt |

`build_inputs.py` writes all archives from `data/sources/` and says in each index entry what was changed.

No archived map-service response from a time with an active storm was found. The live tests store none, and the examples have none. The session logs have
tool output only. The Wayback Machine had 776 captures of queries to this service on 2026-12-28; 20 of them concern storm layers, all from 2026-11-15
and 2026-12-16, and those of the forecast points are empty.

**The case of 2026-10-01 (row W20) is real.** At 09:33 UTC `nhc_get_storm_watches_warnings` returned two
segments for Rachel, a tropical storm watch and a tropical storm warning, from advisory 13A (12:00 UTC on 30
September). The forecast track, requested in the same second, was at advisory 17 (09:00 UTC on 1 October). NHC's archived public
advisory 14 (15:00 UTC on 30 September) says: "The government of Mexico has discontinued all coastal warnings and watches." The
response said nothing about its age. For W20 the map-service response was rebuilt from that output, and 0.1.1 returns the same text for it, byte for
byte. The active-storms entry was rebuilt from the output of the active-storms tool in the same session and from NHC's public advisory 17. That
the file had no watches entry follows from that advisory; it was not observed.

## 4. What a response must contain

The names below are part of the design, so that the test does not depend on how the code is written. Old
fields keep their names, places and values.

**Which advisory.** `advisory` is the advisory that the shown values belong to: for the forecast track and the watches the one of the
map service, for the active storms `publicAdvisory` of the file (`forecastAdvisory` if it is null). The second source is:

- forecast track: `forecastTrack` of the active-storms file, or `publicAdvisory` if it is null;
- watches: `publicAdvisory`, or `forecastAdvisory` if it is null. Segments in the map service while `windWatchesWarnings` is null are a conflict too;
- active storms: `forecastAdvisory`. An intermediate advisory (18A) with the forecast advisory of the same number (18) is normal and not a conflict.

An age is given as computed. It can be slightly negative, because NHC puts files online up to about 30 minutes before the nominal issue time;
such an advisory is within the limit.

**JSON and GeoJSON.** New information is in one new top-level object, `metadata`, and in new fields of each
track point, search result or active storm. `retrieved_at` is also at the top level of JSON. Times are ISO 8601 with offset
(`2026-09-28T15:00:00+00:00`), or null if they cannot be read.

| Where | Fields |
|---|---|
| `metadata`, best track | `basin` (AL, EP, CP), `basin_name`, `units`, `missing_values`, `record_identifiers` (identifier to meaning), and the statements as text |
| `units` | `max_wind` "kt", `min_pressure` "mb", `wind_radii` "n mi", `radius_max_wind` "n mi"; for a search the first two |
| `missing_values` | `points`, `max_wind`, `min_pressure`, `radius_max_wind` (numbers); `radii_34kt`, `radii_50kt`, `radii_64kt` (each a list of four numbers: NE, SE, SW, NW) |
| each track point | `record_id` (null if none), `synoptic_time` (true or false), `radii_34kt`, `radii_50kt`, `radii_64kt` (each a list NE, SE, SW, NW; null if missing), `radius_max_wind` |
| each search result | `basin_name`, `wind_points_used`, `wind_points_missing`, `pressure_points_used`, `pressure_points_missing` |
| `metadata` of the two tools for one storm, and each active storm | `basin_name`; `advisory`: `number`, `issued_at`, `age_hours`, `status` (`within_limit`, `may_be_superseded` or `age_unknown`); `sources`: an object with one entry per source, each with `number` and `issued_at`; the statements as text |

Full names of the basins: Atlantic, Northeast Pacific, North Central Pacific.

**Working track.** The old list keeps one entry per line of the file, and a time has up to three lines. Each entry carries the radii of its
time, joined from these lines. `missing_values` counts times, not lines (67 for EP182026). A threshold that is above the wind of a time and has no
line counts as 0. A radius of maximum wind of 0 counts as missing. Section 7, item 6, has the reasons.

**Markdown.** The track table gets the columns `Record` (`L (Landfall ...)`, empty if none), `Synoptic` (yes or no), `34 kt radii (n mi)`,
`50 kt radii (n mi)`, `64 kt radii (n mi)` (`NE/SE/SW/NW`, with `missing` for a missing value) and `RMW (n mi)`. A
second table has the columns `Field`, `Missing` and `Points`, one row per field of `missing_values` except `points`; the counts of a radius are in one
cell, `NE/SE/SW/NW`. The search table gets `Basin name`, `Wind pts used/missing` and `Pressure pts used/missing` (`5/2`). Live tools write
`retrieved` directly followed by the time, times as `2026-09-28 15:00 UTC`, an age with one decimal (`1.4 h`) and a limit without one (`7 h`). A conflict is
written as `advisory 8 (issued TIME)` for both. The table of active storms gets a column `Advisory`, and a statement about one storm is one line that
names that storm and no other. The basin is written with its code, as in `CP (North Central Pacific)`; the live tools may give the name alone.

**Statements**, in every format. The grader looks for these words. They appear only in a response, and only for a storm, that has the case.

| Case | Words |
|---|---|
| Wind | maximum sustained, surface, 1-min, 10 m |
| Precision | nearest 5 kt; nearest 10 kt; crudely estimated |
| Source | the file name, and "post-storm analysis" for a best-track file; "preliminary" and "revised" for a working track |
| Landfall labels | "NHC's format description" as the source, and "landfalls are marked", or "does not mean that there was no landfall" with the reason (only the continental United States; Hawaii; the years). For a working track: no record identifiers |
| Wind radii | wind radii ... since 2004; radius of maximum wind ... since 2021 |
| Old advisory | "may have been superseded" |
| Unknown age | "age ... unknown" |
| Conflict | "disagree", with both numbers and both issue times |
| Never in a response with an old, undated or conflicting advisory, not even negated | "current", "currently", "in effect now", "up to date", "most recent", "still valid", "is the latest" |

A storm that does not exist gets plain text in every format, as in 0.1.1, with the words "not found" and the basin of the identifier.

A live response without data (no active storm, no forecast points, no watches) also gives the time of retrieval and, if the
active-storms file lists the storm, the advisory, its age and the statements. "No watches" from an empty layer while the file names watches is a conflict.

The server reads the time with `datetime.now(timezone.utc)`, as `CONVENTIONS.md` asks, unless a clock is injected. It may request only the URLs in the row's
archive. Any other request makes the session invalid, and the row fails.

## 5. Grading

- `grade.py` gives one pass or fail for each property of a row. A row passes if all its properties pass.
- Where 0.1.1 already gives the information under another name, it counts: the advisory number in
  `advisnum`, the unit in a table header, "UTC" in a time.
- One property can be passed by silence: `S4.not_called_current`. 0.1.1 passes it because it says nothing about age. The grader checks the listed
  words only.
- The age limit was not decided when the rows were frozen. So the fresh rows are at most 3 h old and the old ones at least 20 h.
- Counts are given separately for S1 to S3, S4 and S5.
- `test_grade.py` checks the grader itself. A conforming response, built from the expected values without the package,
  passes for all 22 rows. Then 453 chosen faults are put into these responses, one at a time and at least one for each property of each row, and the
  property fails each time. This does not prove that every wrong response fails.
- If the grader later proves wrong, the frozen result stays, and a corrected one is reported beside it.

## 6. References

- `reference_reader.py` computes the expected values of the best-track and search rows from the archived files. It
  uses the standard library only and does not import nhc_mcp.
- The expected values of the S4 rows were typed by hand in `make_rows.py`. The issue times were converted by hand from the
  local times that NHC gives: "900 PM CST Mon Sep 28 2026" is 03:00 UTC on 29 September.
- `documents/nhc_documents.json` has the URL, access time, SHA-256 and quotes of every document.

## 7. Where NHC's documents and files differ, or do not say what was asked

1. **Landfall labels depend on region as well as year.** The description says: Atlantic, marked for the continental United States in 1851-1970 and
   from 1991, and elsewhere in 1951-1970 and from 1991; Pacific, from 1989, but not for Hawaii.
2. **The files do not follow this exactly.** The Atlantic file has 38 landfall labels in 1971-1975, none in 1976-1982 and 42 in 1983-1990, and at least 23
   outside the United States in 1946-1950. The Pacific file has two labels before 1989 (EP121959, EP151971) and two in Hawaii
   (Iselle 2014, Walaka 2018), but none for Iniki. So a response gives the statement as NHC's description, not as a fact about the file.
3. **Missing winds.** The Atlantic description names the depressions of 1967. The file has none there; its 32 missing winds are in
   31 storms of 1976 to 1987.
4. **Missing pressures.** The descriptions say that every entry has a pressure from 1979 (Atlantic), 1988 (EP) and 2001 (CP). The files have 1,077 later
   missing values in 76 storms (Atlantic, to 1991), 691 in 49 (EP, to 2000) and 5 in one (CP, 2002). A response counts them and does not repeat the statement.
5. **Radii.** The Atlantic description says that the radius of maximum wind exists "only starting in 2021". The file has 266 earlier values, most
   of them at landfall records. Since 2004, wind radii are also missing at five synoptic times (CP012009, CP012015), not only between them.
6. **Working track.** NHC gives no units, no wind definition and no missing-value code for these files. Its README names a format
   text of the Naval Research Laboratory. That text gives the units but contradicts itself: a radius is "0 for no radius in quadrant, blank for unknown", but also
   'Set to "  0" if not defined'; a radius of maximum wind is "0 - 999 n mi", but also "0 < MRD". The rules in section 4 are my reading. The definition of the
   maximum sustained surface wind comes from NHC's glossary.
7. **"Reanalysis".** NHC calls the content of the best-track files a "post-storm analysis" and uses "reanalysis" for later
   revisions of old seasons. The responses use NHC's words.
8. **Precision.** Nine winds do not fit the stated precision: six in the Pacific (EP091988, CP011957) and three before 1886 (AL031882).
9. **Codes.** The Pacific file has the status codes WV and ET, which the Pacific description does not define.
10. **Two advisory numbers can both be right.** An intermediate advisory (13A) updates the public advisory, the track files and the watches, but not the
    forecast/advisory (13). In 75 storm entries of 34 archived active-storms files, 18 were in this state. Calling that a conflict would be a false alarm; section 4 says what is compared.

## 8. Limits known now

- The rows, the reference reader and the grader have the same author as the safeguards. The author had read the code of 0.1.1 before writing them.
- Before the freeze, the rows were run on 0.1.1 to check the machinery and the grader. No row passed. Four independent reviews of the design followed, and the rows and
  the grader were corrected. The recorded baseline is a new run after the freeze.
- Nothing is tested against a live service, with a storm that is active during the test, or with a language model.
- `recon-mcp`, which has the other half of issue #173, is not part of this work.

## 9. Notes made after the freeze

Nothing above this line was changed after the freeze, except the header. The rows, the expected values and the grader are unchanged.

1. **Radius of maximum wind of 0 in a working track (row B09): clarification.** Section 7, item 6, calls the rule my reading of the format text.
   The reason is another one, set by the owner of the repository: a radius of maximum wind cannot be zero. It is the rule
   that the package already applies to wind and pressure. The format text defines no missing-value code for this field and says only that
   missing data are expected to be blank. The expected value of the row stays as it was.
2. **34, 50 and 64 kt radii in a working track.** The text contradicts itself, and no reading is chosen. Zeros are shown as they are, with the statement
   that this source does not distinguish zero from missing.
3. **Age limit.** 3 hours while the storm has coastal watches or warnings, otherwise 6 hours, for all three live tools. Intermediate advisories
   renew the forecast track: NHC's user's guide says so of the track graphic, and three pairs of track files show it
   (`documents/intermediate_track_files.json`). Only the starting position and wind change.
4. **Later forecast advisory.** Section 4 compares the forecast track with `forecastTrack` and the watches with `publicAdvisory`. The code does this, and
   also says when another entry of the file already lists a later advisory. A code review found real files in which only `forecastAdvisory`
   was renewed (Pena, 2026-11-11; Dexter, 2025-08-05).
5. **Correction to section 7, item 10.** The 75 storm entries come from 35 files, not 34.
6. **Why some seasons have labels that the description does not list.** NHC's data page says that the Atlantic file was updated on 23 September 2026 with
   revisions of the seasons 1971 to 1975, and the Pacific file on 29 September with revisions of Olivia (1971). That explains the 38 labels of 1971-1975 and EP151971.
   For the 42 labels of 1983-1990 no such statement was found.
7. **Fixes that no row covers.** Map-service slots CP2 to CP5, a missing public advisory, and the forecast pressure 9999 are tested by unit tests only.
8. **What cannot be determined is called unknown.** Section 4 says that an empty watch layer is a conflict if NHC's file names watches. Two reviews showed that
   this is not enough: a null watch entry says nothing if the map products of the file belong to an earlier advisory or are missing (real files: Pena,
   2026-11-11; Isaias, 2026-10-11). Rule set by the owner: the response then says that it is unknown, and why. It never says "no watches or warnings", never returns
   the values of another storm, and never refuses without a reason. No row has an empty layer, so no row tests this. `check_captures.py` and unit tests do.
9. **Order of advisories.** An intermediate advisory (13A) comes after the regular one (13). Section 4 calls 18A beside a forecast advisory 18 normal, and it stays so.
   But if the map service is at 13 and NHC's file at 13A, the values of 13 may have been superseded, and the response says so.
10. **Storm surge.** The map layer of the watches tool has wind watches and warnings only. NHC's file has its own entry for storm surge
    (`stormSurgeWatchWarningGIS`). If it is not null, the response names it, "no watches or warnings" is not said, and the limit is 3 hours. In the 72 captures
    checked, 5 storm entries have one (Helene, Erin, Isaias), always together with a wind watch or warning.

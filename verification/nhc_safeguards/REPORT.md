# Report: five scientific safeguards for nhc-mcp 0.2.0

2026-12-29. Design and limits: `DESIGN.md`. Repeat everything: `./run_all.sh` (about one minute, offline).

## 1. Results on the frozen rows

Rows, expected values and grader were frozen in commit `a55434e`, before any change to the package. They were not changed after that.

| Run | Code | Rows passed | S1-S3 | S4 | S5 |
|---|---|---|---|---|---|
| Baseline | 0.1.1 from PyPI | 0 of 22 | 0 of 9 | 0 of 9 | 0 of 4 |
| First run | commit `5c95945`, before any fix | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |
| Second run | wheel `b5f44fd3baca`, after the first review | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |
| Third run | wheel `5046bf56d3c3` (commit `4fab74a`), after the third review | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |
| Final run | wheel `183b7208ccd5` (commit `65bf8d2`), after the final review | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |

Every file of the final run is identical to that of the third run, so the third run has no folder of its own; it is in the history of `results/final_0.2.0`.

**The rows found none of the defects of section 2.** All of them were found by reviews, by reading responses and by the check on real captures. "22 of 22" says
that the rules written before the code are met. It does not say that the code is correct.

## 2. Every finding of the reviews

An earlier version of this report said that all defects of the first review were fixed. That was wrong: of the 29, 24 were fixed, four only in part (A1, A2, A4, A11), and one was left (A12). All
29 are fixed now.

There were four reviews. The first had 29 findings (A). The second had 35 (B); **8 of them repeat a finding of the first**, mostly because its fix was incomplete. The third was limited to the
lines changed since the second. It had 18 findings, 13 different ones (C); by the rule set for it, only findings where a response says something false or hides a value were fixed, and these 13 are all of that
kind. Everything else from the third review went into a draft issue. Four points of that draft were fixed afterwards (section 7).

The fourth and final review (D) was limited to the lines changed since the third, these four fixes included. Its rule: a finding is fixed only if a real file shows it, or if 0.2.0 is worse than 0.1.1 in it. It had 12
findings, none of them critical or medium. It found no false statement and no wrong value with real files. By its rule no review followed: the last three fixes (D2, D3, D10) are covered by unit tests, the frozen rows, all storms and
the captures only.

"False" means: because of this, a response could state something false or hide a watch, warning or value.

### First review

| | Finding | In 0.1.1 | False | State | Test |
|---|---|---|---|---|---|
| A1 | A layer with two advisories is described by its first row | yes | yes | fixed | `test_layer_that_mixes_advisories` |
| A2 | A map-service slot that holds another storm returns that storm | yes | yes | fixed | `test_which_storm_a_feature_belongs_to`, `test_partly_renewed_slot` |
| A3 | A sentence about `lastUpdate` appears when no time can be read | no | yes | fixed | `test_no_advisory_at_all`, `test_values_belong_to_the_public_advisory` |
| A4 | A later advisory in NHC's file is not mentioned | no age was given | yes | fixed | `test_later_forecast_advisory_in_the_file`, `test_order_of_advisories` |
| A5 | A storm without a slot is called "not found among active storms" | yes | yes | fixed | `test_storm_without_a_slot` |
| A6 | Null pressures are not counted | no | yes | fixed | `test_pressure_that_is_null_is_counted_too` |
| A7 | Issue times with AM/PM and GMT are not read | no | no ("unknown") | fixed | `test_local_times` |
| A8 | An empty watch layer is explained as "too weak or too far from land" although NHC's file names watches | yes | yes | fixed | `test_watches_are_unknown` |
| A9 | A conflict on watches does not name the advisory of the file | no | no | fixed | `test_watches_are_unknown`, `test_watch_segments_alone_set_the_short_limit` |
| A10 | A time that cannot be read is called "not given" | no | yes | fixed | `test_comparison_of_advisories` |
| A11 | One incomplete entry fails the whole call; a file without a list is read as "no storms" | yes | yes | fixed | `test_incomplete_active_storms_file`, `test_malformed_advisory_does_not_hide_other_storms`, `test_feature_without_attributes` |
| A12 | Forecast points are not sorted by hour, because the hours are decimals | yes | no (order only) | fixed | `test_forecast_points_are_sorted_by_hour` |
| A13 | The age is rounded twice (off by 0.1 h) | no | yes | fixed | `test_age_is_not_rounded_twice` |
| A14 | With parallel calls the response can name a file that was not read | no | yes | fixed | `test_parallel_calls_name_the_file_that_was_read` |
| A15 | A broken working track is reported like a storm that does not exist | yes | yes | fixed | `test_unusable_working_track`, `test_timeout_of_the_working_track` |
| A16 | The search gives its time of retrieval only in JSON | no | no | fixed | `test_search_names_every_file_that_it_counts` |
| A17 | The search names only the files of the storms shown, not of all counted | no | yes | fixed | `test_search_names_every_file_that_it_counts` |
| A18 | The help text of the search leaves out `cp` | yes | no | fixed | `test_search_help_names_all_basins` |
| A19 | Blanks in the identifier come back in the response | yes | no | fixed | `test_identifier_is_normalised` |
| A20 | JSON does not say in which order the four radii are | no | no | fixed | `test_order_of_the_quadrants_is_stated` |
| A21 | The search credits only NHC for storms of the Central Pacific | no | yes | fixed | `test_search_names_every_file_that_it_counts` |
| A22 | `DESIGN.md` lacks the reason for a radius of maximum wind of 0 | document | no | fixed |  |
| A23 | README and `server.json` were not updated yet | document | no | fixed |  |
| A24 | UTC is credited to a text that does not mention it | no | yes | fixed | `test_units_of_a_working_track_name_their_source` |
| A25 | The text says "missing", the table says "None" | no | yes | fixed | `test_counts_in_every_format` |
| A26 | With an empty layer the origin of the advisory number is not stated | no | no | fixed | `test_empty_forecast_layer` |
| A27 | "The file repeats a time" is said also when it does not | no | yes | fixed | `test_working_track_without_repeated_times` |
| A28 | "NHC updates past seasons" has no source for the Pacific file | no | no | fixed | `test_source_status` |
| A29 | Identifier I has the Atlantic wording also for Pacific storms | no | yes | fixed | `test_identifier_words_of_each_file` |

### Second review

| | Finding | Repeats | In 0.1.1 | False | State | Test |
|---|---|---|---|---|---|---|
| B1 | "No active tropical cyclones" for a file without a list or with unreadable entries only | A11 | yes | yes | fixed | `test_incomplete_active_storms_file` |
| B2 | The frozen test and its results are in one pull request |  | process | no | open: merge with a merge commit |  |
| B3 | **Critical.** "No watches or warnings currently in effect" although NHC's file has no entry for that advisory |  | yes | yes | fixed | `test_watches_are_unknown`, `test_no_watches_when_that_is_known`, `check_captures.py` |
| B4 | **Critical.** An answer of the map service without a list of features is read as "no watches" |  | yes | yes | fixed | `test_broken_map_service_answer` |
| B5 | **Critical.** The slot check refuses the right storm if a field is empty, and lets another one through | A2 | partly | yes | fixed | `test_which_storm_a_feature_belongs_to` |
| B6 | A partly renewed slot gives a shortened forecast without a word | A2 | no | yes | fixed | `test_partly_renewed_slot` |
| B7 | The slot check ignores the season | A2 | yes | yes | fixed | `test_which_storm_a_feature_belongs_to` |
| B8 | 13A is not recognised as later than 13; unreadable numbers are ignored | A4 | no age was given | yes | fixed | `test_order_of_advisories`, `test_intermediate_advisory_supersedes_the_regular_one` |
| B9 | In a mixed layer the header has number and date of one advisory, time and age of another | A1 | no | yes | fixed | `test_layer_that_mixes_advisories` |
| B10 | For a storm without a slot the watches named by NHC's file are not mentioned |  | yes | yes | fixed | `test_watches_are_unknown` |
| B11 | A page instead of the best-track file is kept for 12 hours and read as "no such storm" |  | yes | yes | fixed | `test_page_instead_of_the_best_track_file` |
| B12 | A storm that is listed twice: the first entry decides |  | yes | yes | fixed | `test_storm_listed_twice`, `test_storm_listed_twice_with_the_same_advisory` |
| B13 | **Critical.** A test fails from 1 January 2027, because it uses the system clock |  | yes | no | fixed | `test_best_track_atcf_for_recent_storm` |
| B14 | No test checks the values of the wind radii |  | no | no | fixed | `test_every_radius_of_one_point` |
| B15 | No test has an empty watch layer with an unreadable issue time |  | no | no | fixed | `test_watches_are_unknown` |
| B16 | No test checks the new markdown columns and GeoJSON fields |  | no | no | fixed | `test_every_radius_of_one_point` |
| B17 | Timeouts and 404 of a working track are not tested |  | yes | no | fixed | `test_timeout_of_the_working_track`, `test_best_track_atcf_fallback_to_hurdat2` |
| B18 | No test has two active storms |  | no | no | fixed | `test_two_storms_keep_their_own_statements` |
| B19 | Three cases of the order of advisories are not tested |  | no | no | fixed | `test_order_of_advisories`, `test_comparison_of_advisories` |
| B20 | Text from NHC's servers goes into statements and tables without cleaning |  | partly | only with forged data | open: draft issue |  |
| B21 | One malformed number or time fails the whole list | A11 | no | no (error) | fixed | `test_malformed_advisory_does_not_hide_other_storms` |
| B22 | A copy of an NHC web page is committed |  | on `main` too | no | kept by decision (README.md) |  |
| B23 | A best-track header with a negative count makes the parser run forever |  | yes | no (no answer) | fixed later | `test_header_with_an_impossible_count` |
| B24 | The search has no upper limit for `limit` |  | yes | no | open: draft issue |  |
| B25 | Best-track and search calls take about twice as long |  | no | no | open: draft issue |  |
| B26 | The header of `DESIGN.md` says that nothing else was changed |  | document | no | fixed |  |
| B27 | The changelog says that a missing radius is never shown as 0 |  | document | no | fixed |  |
| B28 | A feature without attributes makes the forecast tool fail | A11 | yes | no (error) | fixed | `test_feature_without_attributes` |
| B29 | A new error text does not say what to do next |  | no | no | fixed | `test_broken_map_service_answer` |
| B30 | Issue time and age are cut out of a display text |  | no | no | fixed | `test_two_storms_keep_their_own_statements` |
| B31 | The README names the wrong place for the new fields of active storms |  | document | no | fixed |  |
| B32 | A docstring does not mention the radius of maximum wind |  | document | no | fixed |  |
| B33 | `run_all.sh` says two environments, it makes three |  | document | no | fixed |  |
| B34 | `verification/README.md` leaves out this package |  | document | no | fixed |  |
| B35 | 75 storm entries are said to come from 37 files and from 35 |  | document | no | fixed (section 4) |  |

Open: B2, B20, B24, B25. None of them makes a response false with real data.

### Third review

All 13 could make a response false or hide something, and all are fixed.

| | Finding | In 0.1.1 | Input | Test |
|---|---|---|---|---|
| C1 | A storm surge watch or warning in NHC's file is not mentioned | yes | real for the filled layer | `test_storm_surge_warning_is_mentioned` |
| C2 | If the map service fails, what NHC's file says about watches is not told | yes | real kind of failure | `test_map_service_fails_but_the_file_names_watches` |
| C3 | "No watches" between two updates of NHC's file (a window of seconds) | yes | constructed | `test_watches_are_unknown` |
| C4 | "No watches" after a corrected public advisory with the same number | yes | constructed | `test_watches_are_unknown` |
| C5 | "No watches" for a storm listed twice, depending on the order | yes | constructed | `test_storm_listed_twice_with_the_same_advisory` |
| C6 | "NHC's files name no advisory" although they name one that cannot be read | no | constructed | `test_unreadable_advisory_of_the_map_service` |
| C7 | "without the name of a storm" for an entry that has a name | no | constructed | `test_which_storm_a_feature_belongs_to` |
| C8 | Theta is accepted for Eta: the name is compared as part of a word | yes | constructed | `test_which_storm_a_feature_belongs_to` |
| C9 | Last season's storm is accepted if its date cannot be read | yes | constructed | `test_which_storm_a_feature_belongs_to` |
| C10 | An advisory without a time is called the oldest | no | constructed | `test_rows_without_a_time_beside_dated_ones` |
| C11 | A blank in the identifier of NHC's file hides the storm | yes | constructed | `test_identifier_with_a_blank` |
| C12 | An advisory number that cannot be read is called "not given" | no | constructed | `test_malformed_advisory_does_not_hide_other_storms` |
| C13 | One unreadable best-track file fails a search for storms of the other | no | constructed | `test_search_with_one_file_missing` |

### Final review

| | Finding | Worse than 0.1.1 | Input | State | Test |
|---|---|---|---|---|---|
| D1 | A code comment says that NHC writes three map products after the watches. In real files this holds for two; the track comes just before the watches or at the same time | no (comment only) | real: 51 entries of the captures | fixed |  |
| D2 | A storm listed twice, the later entry without a slot: the forecast is withheld, with the false reason that the file gives no slot | **yes** | constructed | fixed | `test_storm_listed_twice_and_the_later_entry_has_no_slot` |
| D3 | The identifier of a storm of another basin is called unreadable, so every storm that is not listed is "unknown" | **yes** | constructed | fixed | `test_only_an_unreadable_identifier_is_a_doubt` |
| D4 | The reason for a failed answer of the map service can be hard to read | no | constructed | draft issue |  |
| D5 | If the advisory in NHC's file cannot be read, the response does not say that the two sources could not be compared | no | constructed | draft issue |  |
| D6 | Seven changed lines of the live tools are right, but no test protects them | no | changed code | draft issue |  |
| D7 | A 404 of the best-track file itself still says that the storm may not exist | no | constructed | draft issue |  |
| D8 | A sentence of the changelog on failed servers is not true if the best-track file fails too | no | constructed | sentence corrected |  |
| D9 | A header whose number of points is not a number makes the storm "not found"; with a number that is too large, points of the following storms are returned | no | constructed | draft issue |  |
| D10 | If NHC cannot be reached at all, a search waits for both files one after the other, twice as long as in 0.1.1 | **yes** | constructed | fixed | `test_search_reads_both_files_at_the_same_time` |
| D11 | "It may exist all the same" stands beside "lists the storm" if the working track fails and the best-track file has no points | no | constructed | draft issue |  |
| D12 | Two new sentences of the best-track tools have no test | no | changed code | draft issue |  |

D8 is an exception to the rule: the sentence was corrected, because a changelog must not say what is not true.

Before the first review, reading the responses had shown three more problems: long JSON (84 KB for one storm), a statement that was not clearly attributed to NHC, and one that was not checked. They were
fixed then.

## 3. Every storm of the two best-track files

`check_every_storm.py` compared `nhc_get_best_track` with the reference reader for all storms: **no disagreement**. In a control run with four planted errors it named exactly the four storms.

| | Atlantic | Northeast Pacific | North Central Pacific | All |
|---|---:|---:|---:|---:|
| Storms | 1,988 | 1,180 | 82 | 3,250 |
| Track points | 55,524 | 29,637 | 2,423 | 87,584 |
| Landfall records | 1,213 | 139 | 1 | 1,353 |
| Other record identifiers | 83 | 16 | 0 | 99 |
| Points between synoptic times | 1,097 | 120 | 1 | 1,218 |
| Missing wind | 32 | 0 | 0 | 32 |
| Missing pressure | 30,331 | 11,626 | 1,188 | 43,145 |
| Missing 34 kt radii (the same for 50 and 64 kt; four per point) | 174,876 | 73,800 | 5,312 | 253,988 |
| Missing radius of maximum wind | 52,554 | 27,218 | 2,342 | 82,114 |

## 4. Real captures of NHC's active-storms file

`check_captures.py` runs the active-storms tool and the watches tool on 37 captures from the Wayback Machine (2022 to 2026), each at its own time. The expected values are computed from the file alone. **No
disagreement** in 75 storm entries. They come from 35 of the files; the other two have no storm.

| | Entries |
|---|---:|
| Advisory within the limit | 73 |
| Advisory that may have been superseded (Barbara, 6 h 11 min; Dexter, 6 h 14 min) | 2 |
| Conflict between public and forecast advisory (Dexter) | 1 |
| Ordinary intermediate advisories, none of them called a conflict | 18 |
| Watches or warnings named in the file | 34 |
| Storm surge watches or warnings named in the file | 4 |
| With an empty watch layer: "No watches or warnings currently in effect" | 37 |
| With an empty watch layer: "unknown" | 38 |
| of these, entries whose watch entry is null | 4 |

In these last cases (Barbara, Dexter, Isaias, Pena) an earlier version of 0.2.0 or 0.1.1 could say "No watches or warnings currently in effect". For Isaias and Pena NHC's public advisories name no coastal watches, so the sentence
was right there, but only by chance.

The Wayback Machine had 72 captures that are not empty. The other 35 were downloaded later and are not in this folder. A run on all 72 (143 storm entries) gave no disagreement either.

## 5. The case of 2026-10-01

It was found while looking for archived responses of the live tools. A session log of that day had the output of three nhc-mcp calls, made while Hurricane Rachel was active. The watches tool gave a tropical
storm watch and a warning from advisory 13A; the forecast track was at advisory 17. NHC's archived advisory 14 had ended all watches and warnings 18.5 hours before the call.

Archived here: the output of the three calls (`data/sources/session_2026-10-01.json`), and the URL and SHA-256 of NHC's advisories 14 and 17. Not archived: the raw responses of NHC's servers. The input of
row W20 was rebuilt from the output, and 0.1.1 returns the same text for it, byte for byte.

## 6. Old fields

`compare_versions.py` compares each response of 0.1.1 with the final one (`results/old_fields.json`). In 16 of 22 rows every old field is there with an identical value, also in all three rows for Ian. The other six rows
have only these differences:

| Row | Old | New | Reason |
|---|---|---|---|
| Q11, search `cp` 2015 | 31 storms, 22 of them EP | 9 storms, all CP | issue #173 |
| Q12, search `ep` 2015 | 31 storms, 9 of them CP | 22 storms, all EP | issue #173 |
| F14, F16, F17 | `mslp` 9999 at 8 of 9 forecast points | null | a pressure of 9999 mb does not exist |
| B10 | "HURDAT2 covers Atlantic (1851-2024) and East Pacific (1949-2024)" | the start years only | the files now reach 2025 |

Over all years the search for `ep` gave 1,262 storms and now gives 1,180; for `cp` it gave 1,262 and now gives 82.

For Ian the point of 2022-09-28 19:05 UTC (26.7N, 82.2W, 130 kt, 941 mb) is now labelled `L`, landfall. So are four others. The JSON response for Ian has 7,933 bytes in 0.1.1 and 17,672 in 0.2.0.

## 7. Fixes outside the frozen rows

No row covers these. Unit tests do.

- Map-service slots CP2 to CP5 (6 tests). The numbers come from the service's own layer list (`documents/nhc_documents.json`, MAP-LAYERS).
- A storm without a public advisory (1 test, and the capture of 2025-07-06, Chantal, which made 0.1.1 fail).
- Forecast pressure 9999 or null is missing and counted (4 tests).
- Forecast points are sorted by hour (9 tests: three formats, three number types).
- Everything about an empty watch layer, a failed or incomplete answer, and the identity of a storm in a slot (section 2).
- Four points of the draft issue, fixed before the final review (21 tests). No real file has any of them:
  - The map service marks its answer as cut off (`exceededTransferLimit`): the list may be incomplete, and if nothing for the storm is in it, the state is unknown. The form of the mark was checked on the live service on
    2026-12-29, with a request for 2 of the 549 records of NHC's breakpoints layer.
  - The map service answers 404, or fails otherwise, for a storm that NHC's file lists: the forecast is unknown. 0.1.1 said "The storm may not exist".
  - A byte order mark in a best-track file hid the storm after it.
  - A header with a negative number of points made the parser run forever. The other storms are read now, and the track of that storm is called unknown.

Left as they are: `wind` is always empty in the active storms, a working track repeats its times, and its minutes are dropped.

## 8. Run time and upstream requests

A best-track or search call takes about twice as long as in 0.1.1 (Ian in JSON: about 0.17 s and 0.37 s; a search over both files: about 0.27 s and 0.6 s), once the file is in memory. The reason is the parser. In every call it reads the
whole file again, as before, but now also the twelve wind radii and the radius of maximum wind of all 87,584 points, although one storm is needed, or none of the radii for a search. The number of upstream requests did not
change. The one exception: if NHC cannot be reached at all, a search over both files sends 12 requests with all retries instead of 6, because it also tries the second file. It reads both at the same time, so the wait is the same.

| Tool | First call, 0.1.1 | First call, 0.2.0 | Second call, both |
|---|---:|---:|---:|
| Active storms | 1 | 1 | 1 |
| Forecast track | 2 | 2 | 2 |
| Watches and warnings | 2 | 2 | 2 |
| Best track, storm of the archive | 2 | 2 | 0 |
| Best track, working track | 1 | 1 | 1 |
| Best track, storm of last season without a working track | 3 | 3 | 1 |
| Search, one basin | 2 | 2 | 0 |
| Search, all basins | 4 | 4 | 0 |

## 9. Other packages and tests

- 1,856 tests pass on CPython 3.11.14, 3.12.3 and 3.13.12, none is skipped (`results/tests_all_packages.json`). It was 1,540; nhc-mcp went from 166 to 482.
- nhc-mcp has 5 tools, the thirteen packages have 94, as before.
- The live tests were not changed. The weekly run has 74 cases in 14 servers (70 passed and 4 skipped on 2026-12-15). The number 71 is from 2026-11-06, for the thirteen packages of the release check: with vdatum-mcp (3), without
  adcirc-mcp (2) and schism-mcp (4).
- One test of nhc-mcp would have failed from 1 January 2027 on (B13). With the clock moved to January 2027 all tests of nhc-mcp pass now, and so did those of the other servers.
- `ian_cross_server`, `ian_multi_server` and `breadth_examples` replay with exit 0. They read archived responses and do not start nhc-mcp, so this says little about the new version. Therefore the new response
  for Ian was also put into the analysis of `ian_cross_server`: the geometry table is identical, and so is every computed value. The report of that package says that the 19:05 UTC record has no landfall label; this
  holds for 0.1.1 only.

## 10. Limits

- The rows, the reference reader, the grader and the code have the same author. The rows are not independent: nine of the 22 concern one storm.
- Eight of the nine S4 rows (F14 to F17, A19, W20 to W22) use constructed inputs. Only A18 uses a file exactly as NHC served it. In the check on captures the empty watch layer is constructed.
- Not tested: a storm that was active during the test, any language model, and `recon-mcp`. The live tools were only called in a short check on 2026-12-28, when no storm was active.
- The age limit follows a schedule. A special advisory can supersede an advisory that is within the limit.
- Storm surge watches and warnings are named, but not returned with their areas.

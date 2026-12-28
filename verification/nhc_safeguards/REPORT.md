# Report: five scientific safeguards for nhc-mcp 0.2.0

2026-12-28. Design and limits: `DESIGN.md`. Repeat everything: `./run_all.sh` (about one minute, offline).

## 1. Results on the frozen rows

Rows, expected values and grader were frozen in commit `a55434e`, before any change to the package.

| Run | Code | Rows passed | S1-S3 | S4 | S5 |
|---|---|---|---|---|---|
| Baseline | 0.1.1 from PyPI | 0 of 22 | 0 of 9 | 0 of 9 | 0 of 4 |
| First run | commit `5c95945`, before any fix | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |
| Final run | wheel `b5f44fd3baca` (0.2.0, commit `f77b80b`) | 22 of 22 | 9 of 9 | 9 of 9 | 4 of 4 |

No row failed on the new code, so no fix was made because of a row.

## 2. Defects found after the first run

The frozen rows found none of these. They are the reason not to read "22 of 22" as "correct".

| Found by | Defect | Now |
|---|---|---|
| reading the responses | JSON grew to 84 KB for one storm, because each number of a list had its own line | short lists on one line |
| reading the responses | a statement was not clearly attributed to NHC; another was not checked | reworded; checked against `lastUpdate` |
| code review | a map-service layer with two advisories was described by its first row | the oldest advisory is described, and the mix is stated |
| code review | a map-service slot that still held another storm returned that storm (also in 0.1.1) | refused, with the name of the other storm |
| code review | a later forecast advisory in NHC's file was not mentioned by two of the three live tools | mentioned by all |
| code review | an empty watch layer was explained as "too weak or too far from land" although NHC's file named watches | no reason is given; the conflict is stated |
| code review | a storm without a slot was called "not found among active storms" (also in 0.1.1) | says that the slot is missing |
| code review | with two parallel calls the response could name a file that was not read | file name and time are kept with the text |
| code review | an empty or broken working track was reported like a storm that does not exist | says that the file could not be used |
| code review | the search gave its time of retrieval only in JSON, and named only the files of the storms shown | in both formats; all files that the total covers |
| code review | null pressures were not counted; ages were rounded twice; AM/PM times in GMT were not read; the order of the radii was missing in JSON; the wording of identifier I for the Pacific; smaller wording errors | fixed |
| code review | the forecast points are not sorted if the map service sends them unsorted (also in 0.1.1; not seen in real data) | left; not part of the five safeguards |

## 3. Every storm of the two best-track files

`check_every_storm.py` compared `nhc_get_best_track` with the reference reader for all storms: **no disagreement**. In a control run with four planted errors
it named exactly the four storms.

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

The active-storms tool was also run on all 37 captures of NHC's file that were collected for the design (75 storm entries, 2022 to 2026). It named two old
advisories (Barbara, 6 h 11 min; Dexter, 6 h 14 min) and one conflict (Dexter). None of the 18 ordinary intermediate advisories gave a false
alarm. This was one run by hand; most of the captures are not in this folder.

## 4. The case of 2026-10-01

It was found while looking for archived responses of the live tools. A session log of that day had the output of three nhc-mcp calls, made while Hurricane Rachel was
active. The watches tool gave a tropical storm watch and a warning from advisory 13A; the forecast track was at advisory 17. NHC's archived
advisory 14 had ended all watches and warnings 18.5 hours before the call.

Archived here: the output of the three calls (`data/sources/session_2026-10-01.json`), and the URL and SHA-256 of NHC's advisories 14 and 17. Not archived: the raw
responses of NHC's servers. The input of row W20 was rebuilt from the output, and 0.1.1 returns the same text for it, byte for byte.

## 5. Old fields

`compare_versions.py` compares each response of 0.1.1 with the new one (`results/old_fields.json`). In 16 of 22 rows every old field is there with an identical value,
also in all three rows for Ian. The other six rows have only these differences:

| Row | Old | New | Reason |
|---|---|---|---|
| Q11, search `cp` 2015 | 31 storms, 22 of them EP | 9 storms, all CP | issue #173 |
| Q12, search `ep` 2015 | 31 storms, 9 of them CP | 22 storms, all EP | issue #173 |
| F14, F16, F17 | `mslp` 9999 at 8 of 9 forecast points | null | a pressure of 9999 mb does not exist |
| B10 | "HURDAT2 covers Atlantic (1851-2024) and East Pacific (1949-2024)" | the start years only | the files now reach 2025 |

Over all years the search for `ep` gave 1,262 storms and now gives 1,180; for `cp` it gave 1,262 and now gives 82.

For Ian the point of 2022-09-28 19:05 UTC (26.7N, 82.2W, 130 kt, 941 mb) is now labelled `L`, landfall. So are four others.

## 6. Fixes outside the frozen rows

Eleven unit tests cover them; no row does.

- Map-service slots CP2 to CP5 (6 tests). The numbers come from the service's own layer list (`documents/nhc_documents.json`, MAP-LAYERS).
- A storm without a public advisory (1 test). The real file of 2025-07-06 (Chantal) made 0.1.1 fail.
- Forecast pressure 9999 is missing and counted (4 tests).

Left as they are: `wind` is always empty in the active storms, a working track repeats its times, and its minutes are dropped.

## 7. Other packages and tests

- 1,709 tests pass on CPython 3.11.14, 3.12.3 and 3.13.12, none is skipped (`results/tests_all_packages.json`). It was 1,540; nhc-mcp went from 166 to 335.
- nhc-mcp has 5 tools, the thirteen packages have 94, as before.
- `ian_cross_server`, `ian_multi_server` and `breadth_examples` replay with exit 0. They read archived responses and do not start nhc-mcp, so this says little about the new version.
  Therefore the new response for Ian was also put into the analysis of `ian_cross_server`: the geometry table is identical, and so is every computed value. The report of that package says that the
  19:05 UTC record has no landfall label; this holds for 0.1.1 only.

## 8. Limits

- The rows, the reference reader, the grader and the code have the same author. The rows are not independent: nine of the 22 concern one storm.
- Eight of the nine S4 rows (F14 to F17, A19, W20 to W22) use constructed inputs. Only A18 uses a file exactly as NHC served it.
- Not tested: a storm that was active during the test, any language model, and `recon-mcp`. The live services were only called in a short check on 2026-12-28,
  when no storm was active: the 6 live tests of the package passed, and four calls of the best-track and search tools gave the expected answers.
- The age limit follows a schedule. A special advisory can supersede an advisory that is within the limit.

# Changelog: nhc-mcp

## 0.2.0 (2026-12-29)

Changes since 0.1.1 (`nhc-mcp-v0.1.1`). No tool is added, and no output field is removed or renamed. The new
information is in new fields: `metadata` and `retrieved_at` at the top level, and new fields of each track point,
search result and active storm. The test, with its rules written before the code, is in
[`verification/nhc_safeguards/`](https://github.com/oceanmodeling/ocean-mcp/tree/main/verification/nhc_safeguards).

### Five scientific safeguards

- **Units and definition of the wind.** Best-track and search responses say what the wind is (maximum sustained surface
  wind, 1-minute average at 10 m), give the units, and give the precision that NHC documents for the basin and year.
- **Record labels and source.** Each track point has its record identifier (`L` is a landfall) and says whether its
  time is synoptic. The response names the source file and its status: post-storm analysis, or a preliminary working track. It
  says when a missing landfall label carries no information.
- **Missing values.** Responses count the missing values of each field. Wind radii and the radius of maximum wind are
  new. In best-track files a missing radius is never shown as 0; in working tracks the source does not
  distinguish the two, and the response says so. The search says how many points each peak wind and minimum pressure used and left out.
- **Age of an advisory.** The three live tools give the advisory number, issue time, age at retrieval and the limit applied:
  3 hours while the storm has coastal watches or warnings, otherwise 6. They say when an advisory may have been superseded,
  when its age is unknown, and when NHC's two sources disagree. What cannot be determined is called unknown, with the reason.
- **Basin.** Every response gives the basin of the storm identifier with its full name.

### Corrected values

- `nhc_search_storms` with `basin="ep"` or `basin="cp"` returned the storms of both Pacific basins (issue #173). It now returns
  those of the requested basin only, and `total_matches` counts only them.
- `nhc_get_forecast_track`: `mslp` is null where the map service has 9999.

### Fixes

- A storm in one of the map-service slots CP2 to CP5 gave an error in the forecast and watches tools.
- A storm without a public advisory in NHC's file made `nhc_get_active_storms` fail for all storms.
- A map-service slot that still held another storm returned that storm's values. Entries are now checked by basin, number,
  name and season. Entries that are left out are mentioned.
- "No watches or warnings currently in effect" is said only if NHC's file supports it: the advisory is within the age limit,
  its map products belong to the same advisory, and it names no watches. Otherwise the response says that it is unknown, and why. This
  also holds if the map service fails.
- `nhc_get_storm_watches_warnings` says when NHC's file names a storm surge watch or warning. The map layer that it reads has wind only.
- `nhc_search_storms` returns the storms of the other file if one of the two best-track files cannot be read, and says that storms can be missing.
  It reads the two files at the same time.
- An answer of the map service without a list of features was read as "no watches". It is an error now. So is an active-storms file
  without a list of storms, which was read as "no active tropical cyclones".
- A page served instead of the best-track file was kept for 12 hours and read as "no such storm". It is an error now, and is not kept.
- `nhc_get_forecast_track` sorts its points by forecast hour. Before, this worked for whole numbers only, but the map service sends decimals.
- If the working track of a storm cannot be read and the best-track file does not have the storm, the response says so. Before, it read
  like a storm that does not exist.
- If the map service fails for a storm that NHC's file lists, `nhc_get_forecast_track` says that the forecast is unknown, with the
  advisory from NHC's file. Before, a 404 answer gave "The storm may not exist".
- If the map service marks its answer as cut off (`exceededTransferLimit`), the forecast and watches tools say that the list may be
  incomplete, and that the state is unknown if nothing for the storm is in it.
- A byte order mark in a best-track file hid the storm after it. It is removed.
- A best-track header with a negative number of points made the parser run forever. The other storms are read now, and the
  track of that storm is called unknown.

### Known limits

- The `wind` field of `nhc_get_active_storms` is always empty.
- Storm surge watches and warnings are named, but not returned with their areas.
- A best-track or search call takes about twice as long as in 0.1.1, because the wind radii of the whole file are read.
- A working track repeats a time once per wind-radii line, and its times are given without minutes.

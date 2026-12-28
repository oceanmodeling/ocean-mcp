# Changelog: nhc-mcp

## 0.2.0 (unreleased)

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
  new; a missing radius is never shown as 0. The search says how many points each peak wind and minimum pressure used and left out.
- **Age of an advisory.** The three live tools give the advisory number, issue time, age at retrieval and the limit applied:
  3 hours while the storm has coastal watches or warnings, otherwise 6. They say when an advisory may have been superseded,
  when its age is unknown, and when NHC's two sources disagree.
- **Basin.** Every response gives the basin of the storm identifier with its full name.

### Corrected values

- `nhc_search_storms` with `basin="ep"` or `basin="cp"` returned the storms of both Pacific basins (issue #173). It now returns
  those of the requested basin only, and `total_matches` counts only them.
- `nhc_get_forecast_track`: `mslp` is null where the map service has 9999.

### Fixes

- A storm in one of the map-service slots CP2 to CP5 gave an error in the forecast and watches tools.
- A storm without a public advisory in NHC's file made `nhc_get_active_storms` fail for all storms.
- A map-service slot that still held another storm returned that storm's values.
- "No watches or warnings currently in effect" is said only if the advisory is within the age limit and NHC's file agrees.
- A best track that is not found because NHC's server failed is no longer reported like a storm that does not exist.

### Known limits

- The `wind` field of `nhc_get_active_storms` is always empty.
- A working track repeats a time once per wind-radii line, and its times are given without minutes.

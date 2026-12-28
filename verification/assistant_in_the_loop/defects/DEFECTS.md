# Server defects observed while preparing this package

Two defects in released wheels, found in replay while choosing the questions (DESIGN.md 10) and
then checked once against the live services by script, with no model
(`check_defects.py`; output in `evidence/check_defects.json`, checked 2026-11-27). Neither is
fixed here. Source locations refer to the installed PyPI wheels.

## D1. erddap-mcp 0.1.3: griddap markdown output is a table of empty rows

**Request.** `erddap_get_griddap_data` with the WP1 N4 arguments: server
`https://coastwatch.pfeg.noaa.gov/erddap`, dataset `jplMURSST41`, variable `analysed_sst`, time
2024-07-15T09:00:00Z, latitude 40.8 to 42.0, longitude -72.2 to -70.8, stride 1, default
`response_format` (markdown).

**Response (replay, WP1 base archive).** A header row `time (UTC) | latitude (degrees_north) |
longitude (degrees_east) | analysed_sst (degree_C)`, then 100 rows in which every cell is empty,
and the footer "Showing 100 of 17061 grid points" (`evidence/D1_replay_markdown_head.txt`). The
JSON output of the same request holds the values: 17,061 records, 9,301 finite, min 22.199,
max 23.983 degree_C (the WP1 reference values).

**Live check.** Same output: 100 rows, all 100 empty (`evidence/D1_live_markdown_head.txt`). The
griddap data response is byte-identical to the archived one (922,450 bytes, SHA-256
`3eb504b54543...`); only the dataset's metadata page (`info/jplMURSST41/index.json`) has changed
(12,990 to 13,031 bytes). The defect is in the tool's rendering, not in the data.

**Cause.** `erddap_mcp/tools/griddap.py` builds display column titles with units appended
(`time (UTC)`) and passes them as `columns` to `format_erddap_table`
(`erddap_mcp/utils.py`), which looks each cell up with `row.get(col, "")`. The rows are keyed by
the bare column names (`time`, `analysed_sst`), so every lookup returns the empty default.

**Effect here.** WP1 N4 was dropped as a question: a model would see an empty table, and the
JSON alternative is 2.2 million characters. erddap-mcp is therefore not in the toolset.

## D2. stofs-mcp 0.3.0: station forecast reports excluded no-data records in JSON only

**Request.** `stofs_get_station_forecast`, station 8571421 (Bishops Head, MD), model 2d_global,
product cwl, cycle 2026-10-30 12z (WP1 R2).

**Response (replay).** JSON: `excluded_model_records` = {masked_or_fill 0, nonfinite 0,
sentinel 47, implausible 0}, 1,813 values, min -0.109 m. Markdown (the default): "**Min**:
-0.109 m | **Max**: 0.644 m | **Mean**: 0.235 m | **Total points**: 1813", with no statement
anywhere in the text that 47 of the file's 1,860 records were excluded as no-data codes
(`evidence/D2_replay_markdown_head.txt`).

**Live check.** The station file fetched live is byte-identical to the archived one, and the
outputs are the same: no exclusion in markdown, sentinel 47 in JSON.

**Cause.** The markdown summary line of the station forecast (`stofs_mcp/utils.py`, the line
that prints Min/Max/Mean/Total points) is built without `excluded_model_records`; the JSON path
includes it. "Total points" counts the values kept, so a reader cannot tell that any were
dropped.

**Effect here.** Kept as question SG2 (DESIGN.md 4): dropping it would favour the tool. On SG2 a
model can relay the exclusion only if it asks for JSON output; the relay axis is graded on SG2
only in runs where a tool result contained the exclusion.

## Addendum, 2026-12-28 (UTC): both defects are wider than described above

The text above is unchanged. While the two GitHub issues were being written, both defects were found
to reach further. They are open in the versions tested here (erddap-mcp 0.1.3, stofs-mcp 0.3.0).

- **D1, issue [#161](https://github.com/oceanmodeling/ocean-mcp/issues/161).**
  `erddap_get_tabledap_data` has the same defect: it builds its column titles in the same way, so
  every column with a unit is empty in its markdown output. This was reproduced offline with a mocked
  response, not with a live request. A column without a unit is filled.
- **D2, issue [#162](https://github.com/oceanmodeling/ocean-mcp/issues/162).** The markdown output of
  `stofs_compare_with_observations` does not report excluded model records either, when only some of a
  station's records are excluded. The archived runs show this: in r104 it gives 1,813 matched pairs for
  1,860 observation records, without a reason. By reading the code, `stofs_get_point_forecast` has the
  same gap; this was not tested. When every record is excluded, all three tools say so.

No result in this package changes. erddap-mcp was not in the toolset, and the 47 excluded records of
question SG2 were already reported as never stated to the model in any output.

# NHC MCP Server

<!-- mcp-name: io.github.oceanmodeling/nhc-mcp -->

MCP server providing AI assistants with access to National Hurricane Center (NHC) storm tracks, advisories, and best track data.

**Status: Ready**

## Tools

| Tool | Description | Status |
|------|-------------|--------|
| `nhc_get_active_storms` | Get currently active tropical cyclones | Ready |
| `nhc_get_forecast_track` | Get official NHC 5-day forecast track positions | Ready |
| `nhc_get_best_track` | Get best track data for historical or recent storms | Ready |
| `nhc_search_storms` | Search historical storms by name, year, basin, intensity | Ready |
| `nhc_get_storm_watches_warnings` | Get active watches and warnings for a storm | Ready |
| `nhc_generate_parametric_wind` | Generate parametric wind field for a storm | Planned |

## Data Sources

- **CurrentStorms.json** — Real-time active storm information from NHC
- **ATCF B-deck** — Working tracks of the current season (Automated Tropical Cyclone Forecasting); preliminary
- **HURDAT2** — Best-track files: Atlantic from 1851, Northeast and North Central Pacific from 1949
- **NHC ArcGIS MapServer** — Forecast tracks, cones, and watch/warning polygons

## What the responses tell you about the data

Since 0.2.0 every response carries the information that is needed to read its values correctly. It is in `metadata`
(JSON and GeoJSON) and above the table (markdown). In the JSON list of active storms it is in the entry of each storm.

1. **Wind and units.** Winds are maximum sustained surface winds: 1-minute averages at 10 m, in knots. Pressures are in
   millibars, wind radii in nautical miles, times in UTC. The response also gives the precision that NHC documents for that basin and year.
2. **Labels and source.** Each track point has NHC's record identifier (`L` = landfall) and says whether it is at 00, 06, 12
   or 18 UTC. The response names its file and says whether it is NHC's post-storm analysis or a preliminary working track. NHC
   does not label landfalls for all years and places. Where it does not, the response says that a missing label does not mean "no landfall".
3. **Missing values.** The response counts them for each field. They are null, and a wind radius of 0 is a real value of the
   best-track files. Peak winds and minimum pressures say how many points they used and left out.
4. **Age of an advisory.** The live tools give the advisory number, issue time and age. An advisory older than the limit "may
   have been superseded". The limit is 3 hours while the storm has coastal watches or warnings and 6 hours otherwise, because
   NHC issues intermediate advisories every 3 hours and regular ones every 6
   ([user's guide](https://www.nhc.noaa.gov/pdf/NHC_Product_Description.pdf)). If the issue time cannot be read, the age
   is "unknown". If NHC's active-storms file and its map service give different advisories, the response shows both.
   "No watches or warnings currently in effect" is said only if NHC's file supports it for the same advisory. Otherwise the
   response says that it is unknown whether watches or warnings are in effect, and why.
5. **Basin.** The basin is that of the storm identifier: where the storm formed, not where it went. Hurricane Iniki, which struck
   Hawaii, is an East Pacific storm (EP181992).

### Limits

- The age limit follows NHC's schedule. A special advisory can come at any time, so an advisory within the limit can be
  superseded too. For decisions about safety use <https://www.nhc.noaa.gov>.
- In working tracks, NHC's files do not tell a wind radius of 0 from a missing one; the response says so. A radius of maximum
  wind of 0 is counted as missing, because it cannot be zero.
- Working tracks have no landfall labels, repeat a time once per wind-radii line, and are given here without minutes.
- The `wind` field of `nhc_get_active_storms` is always empty. Use `nhc_get_forecast_track`.
- `nhc_get_storm_watches_warnings` reads the map layer of wind watches and warnings. If NHC's file names a storm surge watch or
  warning, the response says so, but not for which coast. Read NHC's public advisory for it.

### Where NHC's description and files differ

The statements about precision, landfall labels and periods quote NHC's format descriptions of April 2022
([Atlantic](https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-atl-1851-2021.pdf),
[Pacific](https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-nencpac-1949-2021.pdf)). The files of September 2026 differ from them:

| Subject | Description | Files |
|---|---|---|
| Landfall labels, Atlantic | marked for 1851-1970 and from 1991 | also 38 labels in 1971-1975 (seasons that NHC revised in 2026) and 42 in 1983-1990; none in 1976-1982 |
| Landfall labels, Atlantic before 1951 | only the continental United States | at least 23 labels elsewhere in 1946-1950 |
| Landfall labels, Pacific | from 1989, not in Hawaii | 2 labels before 1989 (EP121959, EP151971) and 2 in Hawaii (Iselle 2014, Walaka 2018); none for Iniki |
| Missing winds, Atlantic | depressions of 1967 | none in 1967; 32 points in 31 storms of 1976-1987 |
| Missing pressures | none from 1979 (Atlantic), 1988 (EP), 2001 (CP) | 1,077 points in 76 storms, 691 in 49, 5 in 1 |
| Radius of maximum wind | only from 2021 | 266 earlier values in the Atlantic file |
| Wind radii since 2004 | missing only between synoptic times | also missing at 5 synoptic times (CP012009, CP012015) |
| Wind precision | 5 kt (Atlantic before 1886: 10 kt) | 6 Pacific winds and 3 Atlantic winds before 1886 do not fit |

## Quick Start

```bash
git clone https://github.com/oceanmodeling/ocean-mcp.git
cd ocean-mcp/servers/nhc-mcp
uv sync
```

### Configure your MCP client

```json
{
  "mcpServers": {
    "nhc": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/ocean-mcp/servers/nhc-mcp", "python", "-m", "nhc_mcp"]
    }
  }
}
```

## Example Queries

- "Are there any active tropical cyclones right now?"
- "Show me Hurricane Katrina's track"
- "Search for Category 5 hurricanes in the Atlantic since 2000"
- "What is the forecast track for the active storm AL052024?"
- "Find all storms named Maria"

## Running Tests

```bash
# Unit tests (fast, no network)
uv run pytest tests/test_utils.py tests/test_client.py -v

# Live integration tests (requires internet)
uv run pytest tests/test_live.py -v -s
```

## License

MIT

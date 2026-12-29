"""What NHC documents about its best-track files, and the statements built from it.

Every sentence below comes from a document of NHC, or names the other source. NHC's
format descriptions date from April 2022 and do not match the newer files in every
detail (README, "Where NHC's description and files differ"). A response therefore
gives these sentences as the description's, not as facts about the file.
"""

from __future__ import annotations

BASIN_NAMES = {
    "AL": "Atlantic",
    "EP": "Northeast Pacific",
    "CP": "North Central Pacific",
}

FORMAT_DESCRIPTION = {
    "AL": "https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-atl-1851-2021.pdf",
    "EP": "https://www.nhc.noaa.gov/data/hurdat/hurdat2-format-nencpac-1949-2021.pdf",
}
FORMAT_DESCRIPTION["CP"] = FORMAT_DESCRIPTION["EP"]
ATCF_README = "https://ftp.nhc.noaa.gov/atcf/README"
DECK_FORMAT = (
    "https://science.nrlmry.navy.mil/atcf/docs/database/new/abdeck.txt"  # US Navy
)
GLOSSARY = "https://www.nhc.noaa.gov/aboutgloss.shtml"

UNITS = {
    "max_wind": "kt",
    "min_pressure": "mb",
    "wind_radii": "n mi",
    "radius_max_wind": "n mi",
    "time": "UTC",
}
RADII_FIELDS = ("radii_34kt", "radii_50kt", "radii_64kt")

WIND_DEFINITION = (
    "Wind is the maximum sustained surface wind: the maximum 1-min average wind at "
    "10 m with an unobstructed exposure ({source})."
)
NO_LABEL = "The absence of a landfall label does not mean that there was no landfall."

DATA_PAGE = "https://www.nhc.noaa.gov/data/"
ATCF_NOTICE = "https://ftp.nhc.noaa.gov/atcf/NOTICE"

_IDENTIFIERS_BOTH = {
    "L": "Landfall (center of system crossing a coastline)",
    "P": "Minimum in central pressure",
    "S": "Change of status of the system",
    "T": "Provides additional detail on the track (position) of the cyclone",
}
RECORD_IDENTIFIERS = {
    "AL": {
        **_IDENTIFIERS_BOTH,
        "I": "An intensity peak in terms of both pressure and wind",
        "C": "Closest approach to a coast, not followed by a landfall",
        "G": "Genesis",
        "R": "Provides additional detail on the intensity of the cyclone when rapid "
        "changes are underway",
        "W": "Maximum sustained wind speed",
    },
    "EP": {
        **_IDENTIFIERS_BOTH,
        "I": "An intensity peak in terms of both pressure and maximum wind",
    },
}
RECORD_IDENTIFIERS["CP"] = RECORD_IDENTIFIERS["EP"]


def archive_status(basins: set[str]) -> str:
    """The status of the best-track files of the given basins."""
    who = "NHC's"
    if basins & {"EP", "CP"}:
        who = "NHC's and the Central Pacific Hurricane Center's"
    return (
        f"{who} post-storm analysis (best-track file). NHC's data page lists revisions of "
        "past seasons."
    )


def identifier_meaning(basin: str, identifier: str) -> str:
    """NHC's meaning of a record identifier, for the file of the given basin."""
    return RECORD_IDENTIFIERS[basin].get(
        identifier, "not defined in NHC's format description"
    )


def wind_precision(basin: str, year: int) -> str:
    """The precision of the wind that NHC documents for this basin and year."""
    by = "NHC's format description: winds are given to the nearest "
    if basin == "AL":
        if year <= 1885:
            return f"{by}10 kt for 1851 through 1885."
        return f"{by}5 kt from 1886 onward."
    if year <= 1969:
        return f"{by}5 kt, but from 1949 through 1969 they are only crudely estimated."
    return f"{by}5 kt."


def wind_precision_of_files(basins: set[str]) -> list[str]:
    """The same for a search, which can cover all years of a file."""
    out = []
    if "AL" in basins:
        out.append(
            "NHC's format description, Atlantic: winds are given to the nearest 5 kt "
            "from 1886 onward and to the nearest 10 kt before."
        )
    if basins & {"EP", "CP"}:
        out.append(
            "NHC's format description, Pacific: winds are given to the nearest 5 kt; "
            "from 1949 through 1969 they are only crudely estimated."
        )
    return out


def landfall_labels(basin: str, year: int) -> str:
    """What NHC's description says about landfall labels for this basin and year."""
    by = "NHC's format description: "
    if basin == "AL":
        if year <= 1950:
            return (
                f"{by}for 1851-1950 only continental United States landfalls are "
                f"marked. {NO_LABEL}"
            )
        if 1971 <= year <= 1990:
            return (
                f"{by}landfalls are marked for 1851-1970 and from 1991 onward; the "
                f"years 1971-1990 are not listed. {NO_LABEL}"
            )
        return (
            f"{by}landfalls are marked for 1951-1970 and from 1991 onward, in the "
            "continental United States and elsewhere."
        )
    if year <= 1988:
        return (
            f"{by}landfalls are marked from 1989 onward; earlier years are not "
            f"listed. {NO_LABEL}"
        )
    return (
        f"{by}from 1989 onward landfalls are marked, but not those in Hawaii. "
        f"{NO_LABEL}"
    )


def archive_statements(basin: str, year: int, missing: dict) -> dict[str, str]:
    """Statements for a storm of a best-track (HURDAT2) file."""
    out = {
        "source_status": archive_status({basin}),
        "max_wind_definition": WIND_DEFINITION.format(
            source="NHC's format description"
        ),
        "wind_precision": wind_precision(basin, year),
        "landfall_labels": landfall_labels(basin, year),
        "radii_period": (
            "NHC's format description: wind radii have been best tracked since 2004, the "
            "radius of maximum wind since 2021; before, missing data are marked -999."
        ),
        "missing_codes": (
            "NHC's format description: a missing pressure, wind radius or radius of "
            "maximum wind is marked -999. This response shows them as missing, None or "
            "null, never as 0. A wind radius of 0 is a value of the file."
        ),
    }
    if basin == "AL" and missing["max_wind"]:
        out["missing_wind"] = (
            "NHC's format description: a wind of -99 marks non-developing tropical "
            "depressions of 1967 that did not have intensities assigned to them. "
            f"This storm has -99 at {missing['max_wind']} of {missing['points']} points."
        )
    return out


def working_track_statements(entries: int, times: int) -> dict[str, str]:
    """Statements for an operational working track (ATCF b-deck)."""
    navy = (
        "The format text of these files (US Naval Research Laboratory, named in NHC's "
        "README)"
    )
    return {
        "source_status": (
            "Operational working track: preliminary. NHC's README of these files says "
            "that best tracks are verified after the season and that revisions are to "
            "be expected."
        ),
        "max_wind_definition": WIND_DEFINITION.format(source="NHC's glossary"),
        "units_source": (
            f"{navy} gives the units of wind, pressure and radii; NHC gives none. Times "
            "are in UTC, as in NHC's notices about these files."
        ),
        "landfall_labels": (
            f"This working track has no record identifiers. {NO_LABEL}"
        ),
        "repeated_times": (
            f"The file repeats a time once per wind-radii line: {entries} entries for "
            f"{times} distinct times. Missing values are counted per time."
            if entries != times
            else f"No time is repeated: {entries} entries for {times} distinct times."
        ),
        "wind_radii_zeros": (
            "34, 50 and 64 kt wind radii: zeros are shown as they are in the file. "
            "This source does not distinguish zero from missing for these fields. A "
            "threshold without a line is shown as 0 if the wind of that time is below "
            "it, and as missing otherwise."
        ),
        "radius_max_wind_zeros": (
            "Radius of maximum wind: 0 is counted as missing, because a radius of "
            "maximum wind cannot be zero. The format text defines no missing-value "
            "code for this field and says only that missing data are expected to be "
            "blank."
        ),
    }

"""Data access for the dashboard.

Every table the app displays comes from `data/*.csv` through this module, or
from a frame the caller passes in `source` (the upload panel keeps those in
Streamlit session state). Two reasons this module exists rather than pages
calling `pd.read_csv` directly:

1. Paths. A bare `pd.read_csv("data/sites.csv")` only resolves when the process
   happens to start in the repository root. Paths here are anchored to this file.
2. Schema. Each loader declares the columns it guarantees, so a malformed CSV
   fails with a message naming the file and the missing column instead of a
   KeyError several frames away in a page.

This module imports no Streamlit, which keeps the loaders and the calculation
modules testable without running a script. See tests/.
"""

from __future__ import annotations

from collections.abc import Mapping
from io import BytesIO
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Columns each dataset must have. Loaders and the upload panel share this map,
# so a file rejected in the UI would also be rejected by the loader.
TABLE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "sites.csv": (
        "site", "region", "country", "employees", "office_area_sqm",
        "lat", "lon", "roof_area_sqm",
    ),
    "scenarios.csv": (
        "scenario", "lighting_upgrade", "hvac_upgrade", "green_roof",
        "low_carbon_materials", "target_kwh_per_sqm",
    ),
    "cost_catalog.csv": (
        "measure", "flag_column", "basis", "unit_cost_eur", "lifetime_years",
    ),
    "vendors.csv": (
        "vendor", "category", "region", "rating", "lead_time_weeks", "risk", "certs",
    ),
    "raid_log.csv": (
        "id", "type", "title", "impact", "likelihood", "owner", "status",
        "mitigation", "due_date",
    ),
    "change_log.csv": (
        "id", "date", "title", "requested_by", "cost_impact_eur",
        "schedule_impact_weeks", "status", "decision", "notes",
    ),
    "standards_checklist.csv": (
        "standard_code", "standard", "category", "owner", "risk_if_failed",
    ),
    "site_standards_status.csv": (
        "site", "standard_code", "status", "evidence", "last_reviewed",
    ),
    "energy_factors.csv": (
        "scope", "name", "electricity_eur_per_kwh", "price_source", "price_year",
        "grid_t_per_kwh", "grid_source", "grid_year", "boundary",
    ),
}

NUMERIC_COLUMNS: dict[str, tuple[str, ...]] = {
    "sites.csv": ("employees", "office_area_sqm", "lat", "lon", "roof_area_sqm"),
    "scenarios.csv": (
        "lighting_upgrade", "hvac_upgrade", "green_roof",
        "low_carbon_materials", "target_kwh_per_sqm",
    ),
    "cost_catalog.csv": ("unit_cost_eur", "lifetime_years"),
    "vendors.csv": ("rating", "lead_time_weeks"),
    "change_log.csv": ("cost_impact_eur", "schedule_impact_weeks"),
    "energy_factors.csv": (
        "electricity_eur_per_kwh", "price_year", "grid_t_per_kwh", "grid_year",
    ),
}

Source = Mapping[str, pd.DataFrame]


def _ensure_columns(name: str, df: pd.DataFrame, required: tuple[str, ...]) -> None:
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(
            f"{name} is missing required column(s): {', '.join(missing)}"
        )


def _ensure_numeric(name: str, df: pd.DataFrame) -> None:
    for column in NUMERIC_COLUMNS.get(name, ()):
        if column not in df.columns:
            continue
        coerced = pd.to_numeric(df[column], errors="coerce")
        bad = df[column].notna() & coerced.isna()
        if bool(bad.any()):
            raise ValueError(
                f"{name} column {column!r} has values that are not numbers"
            )


def validate_energy_factors(df: pd.DataFrame) -> None:
    """The Europe region row is the default tariff and grid factor."""
    _ensure_columns(
        "energy_factors.csv", df, TABLE_REQUIREMENTS["energy_factors.csv"]
    )
    if df.duplicated(["scope", "name"]).any():
        raise ValueError("energy_factors.csv has duplicate scope/name rows")
    europe = df[(df["scope"] == "region") & (df["name"] == "Europe")]
    if europe.empty:
        raise ValueError(
            "energy_factors.csv must include a region row named Europe "
            "(the default tariff and grid factor)"
        )


def load_csv(
    name: str,
    required: tuple[str, ...] = (),
    source: Source | None = None,
) -> pd.DataFrame:
    """Load `data/<name>`, or `source[name]` when an upload overrides it.

    `source` is a mapping of filename to DataFrame. The upload panel stores
    that mapping in session state and passes it here; tests pass it directly.
    """
    if source is not None and name in source:
        df = source[name]
        if not isinstance(df, pd.DataFrame):
            raise TypeError(
                f"{name} override must be a DataFrame, got {type(df).__name__}"
            )
        df = df.copy()
        _ensure_columns(name, df, required)
        return df

    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing data file: {path}")
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"{name} has no columns to read") from exc
    _ensure_columns(name, df, required)
    return df


def parse_upload(name: str, payload: bytes, filename: str) -> pd.DataFrame:
    """Read a CSV or XLSX upload and reject it when required columns are absent.

    The returned frame is what the caller stores. Nothing is written to disk.
    """
    if name not in TABLE_REQUIREMENTS:
        known = ", ".join(sorted(TABLE_REQUIREMENTS))
        raise ValueError(f"Unknown dataset {name!r}. Expected one of: {known}")

    suffix = Path(filename).suffix.lower()
    buffer = BytesIO(payload)
    try:
        if suffix == ".csv":
            df = pd.read_csv(buffer)
        elif suffix == ".xlsx":
            df = pd.read_excel(buffer, engine="openpyxl")
        else:
            raise ValueError(
                f"{filename} is not a CSV or XLSX file. Upload a .csv or .xlsx."
            )
    except ValueError:
        raise
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"{name} has no columns to read") from exc
    except Exception as exc:
        raise ValueError(f"Could not read {filename}: {exc}") from exc

    if df.shape[1] == 0:
        raise ValueError(f"{name} has no columns to read")
    _ensure_columns(name, df, TABLE_REQUIREMENTS[name])
    _ensure_numeric(name, df)
    if name == "energy_factors.csv":
        validate_energy_factors(df)
    return df


def load_sites(source: Source | None = None) -> pd.DataFrame:
    return load_csv("sites.csv", TABLE_REQUIREMENTS["sites.csv"], source)


def load_scenarios(source: Source | None = None) -> pd.DataFrame:
    return load_csv("scenarios.csv", TABLE_REQUIREMENTS["scenarios.csv"], source)


def load_cost_catalog(source: Source | None = None) -> pd.DataFrame:
    """Unit costs per improvement measure.

    `flag_column` joins each row to the matching 0/1 column in scenarios.csv;
    `basis` names the site column the unit cost multiplies.
    """
    return load_csv(
        "cost_catalog.csv", TABLE_REQUIREMENTS["cost_catalog.csv"], source
    )


def load_vendors(source: Source | None = None) -> pd.DataFrame:
    return load_csv("vendors.csv", TABLE_REQUIREMENTS["vendors.csv"], source)


def load_raid_log(source: Source | None = None) -> pd.DataFrame:
    """Risks, Assumptions, Issues and Dependencies, distinguished by `type`."""
    return load_csv("raid_log.csv", TABLE_REQUIREMENTS["raid_log.csv"], source)


def load_change_log(source: Source | None = None) -> pd.DataFrame:
    return load_csv(
        "change_log.csv", TABLE_REQUIREMENTS["change_log.csv"], source
    )


def load_standards_checklist(source: Source | None = None) -> pd.DataFrame:
    return load_csv(
        "standards_checklist.csv",
        TABLE_REQUIREMENTS["standards_checklist.csv"],
        source,
    )


def load_site_standards_status(source: Source | None = None) -> pd.DataFrame:
    return load_csv(
        "site_standards_status.csv",
        TABLE_REQUIREMENTS["site_standards_status.csv"],
        source,
    )


def load_energy_factors(source: Source | None = None) -> pd.DataFrame:
    """Country and region electricity prices and grid emission factors.

    A region row named Europe is required: it is the default when a site's
    country is not in the table.
    """
    df = load_csv(
        "energy_factors.csv", TABLE_REQUIREMENTS["energy_factors.csv"], source
    )
    validate_energy_factors(df)
    return df


def compliance_register(
    site: str | None = None,
    source: Source | None = None,
) -> pd.DataFrame:
    """Checklist joined to per-site status, optionally filtered to one site.

    Passing None returns every site, which is what the "All Sites" view needs.
    """
    checklist = load_standards_checklist(source)
    status = load_site_standards_status(source)
    merged = status.merge(
        checklist, on="standard_code", how="left", validate="many_to_one"
    )
    if site is not None:
        merged = merged[merged["site"] == site]
    columns = [
        "site", "standard", "category", "owner", "status",
        "evidence", "risk_if_failed", "last_reviewed",
    ]
    return merged[columns].reset_index(drop=True)

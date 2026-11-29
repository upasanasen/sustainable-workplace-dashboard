"""Operational carbon, tariffs and green-roof estimates.

The inline version applied one emission factor (0.000233 t CO2e/kWh) and one
electricity price (€0.25/kWh) to every site. Both are kept as the Europe
default, in `data/energy_factors.csv`, so a European figure with no country
row still reconciles with the numbers published from that flat assumption.
Sites resolve country first, then region, then that European default.

Country grid factors are planning values with the source and year stored on
the same row. Ember figures are lifecycle intensities of generation. The New
York figure is an EPA eGRID combustion rate. They are comparable enough to
rank options and are not a market-based Scope 2 inventory.

Green roof
----------
The slider is a coverage percentage, clamped to 0–100. Three effects use it:

* CAPEX — converted roof area times the green-roof unit cost in
  `cost_catalog.csv` (see `calc_costs`).
* Cooling energy — `GREEN_ROOF_COOLING_KWH_PER_SQM_YEAR` (7 kWh) per square
  metre per year. Extensive green roofs are reported to avoid a few to a few
  tens of kWh/m²·year of cooling, depending on climate and the roof they
  replace. One number is used for every site so the slider stays transparent.
  It is not a degree-day model.
* Sequestration — `GREEN_ROOF_SEQUESTRATION_T_PER_SQM_YEAR` (0.5 kg CO2e)
  per square metre per year, a flat credit. Extensive roofs store a modest
  amount of carbon in substrate and plants; this does not model saturation.

Cooling kWh is valued at the site tariff and at the site grid factor.
Sequestration counts as tCO2e only.
"""

from __future__ import annotations

import math

import pandas as pd

from utils import io

# Retained from the original pages. The Europe row in energy_factors.csv
# carries the same numbers; tests fail if the two drift apart.
DEFAULT_GRID_INTENSITY_T_PER_KWH = 0.000233

# Extensive green roof, per square metre converted. See the module docstring.
GREEN_ROOF_SEQUESTRATION_T_PER_SQM_YEAR = 0.0005
GREEN_ROOF_COOLING_KWH_PER_SQM_YEAR = 7.0


def clamp_percent(converted_percent: float) -> float:
    """Coverage as a percentage in [0, 100]."""
    try:
        value = float(converted_percent)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(value):
        return 0.0
    return min(100.0, max(0.0, value))


def _blank(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return str(value).strip() == ""


def _as_record(row: pd.Series, matched_on: str) -> dict:
    return {
        "scope": str(row["scope"]),
        "name": str(row["name"]),
        "matched_on": matched_on,
        "electricity_eur_per_kwh": float(row["electricity_eur_per_kwh"]),
        "price_source": str(row["price_source"]),
        "price_year": int(row["price_year"]),
        "grid_t_per_kwh": float(row["grid_t_per_kwh"]),
        "grid_source": str(row["grid_source"]),
        "grid_year": int(row["grid_year"]),
        "boundary": str(row["boundary"]),
    }


def energy_factor(
    country: str | None = None,
    region: str | None = None,
    source: io.Source | None = None,
) -> dict:
    """Tariff and grid factor for a site, with source and year.

    Match order is country, then region, then the Europe region row.
    `matched_on` is "country", "region" or "default".
    """
    table = io.load_energy_factors(source)

    def lookup(scope: str, name: str) -> pd.DataFrame:
        return table[(table["scope"] == scope) & (table["name"] == name)]

    if not _blank(country):
        hit = lookup("country", str(country))
        if not hit.empty:
            return _as_record(hit.iloc[0], "country")
    if not _blank(region):
        hit = lookup("region", str(region))
        if not hit.empty:
            return _as_record(hit.iloc[0], "region")
    europe = lookup("region", "Europe")
    if europe.empty:
        raise ValueError(
            "energy_factors.csv must include a region row named Europe "
            "(the default tariff and grid factor)"
        )
    return _as_record(europe.iloc[0], "default")


def grid_intensity(region: str | None) -> float:
    """Regional factor, falling back to the European default.

    Country-specific screens should call `energy_factor` so a Swedish site
    does not inherit the European average. This helper remains for callers
    that only know the region.
    """
    return float(energy_factor(region=region)["grid_t_per_kwh"])


def describe_price(factor: dict) -> str:
    return (
        f"{factor['name']}: €{float(factor['electricity_eur_per_kwh']):.3f}/kWh. "
        f"{factor['price_source']} Year {int(factor['price_year'])}."
    )


def describe_grid(factor: dict) -> str:
    return (
        f"{factor['name']}: {float(factor['grid_t_per_kwh']):.6f} t CO₂e/kWh. "
        f"{factor['grid_source']} Year {int(factor['grid_year'])}. "
        f"Boundary: {factor['boundary']}."
    )


def annual_emissions_t(
    kwh: float,
    region: str | None = None,
    grid_t_per_kwh: float | None = None,
) -> float:
    factor = (
        float(grid_t_per_kwh)
        if grid_t_per_kwh is not None
        else grid_intensity(region)
    )
    return float(kwh) * factor


def emissions_saved_t(
    baseline_kwh: float,
    target_kwh: float,
    region: str | None = None,
    grid_t_per_kwh: float | None = None,
) -> float:
    saved = max(0.0, float(baseline_kwh) - float(target_kwh))
    return annual_emissions_t(saved, region=region, grid_t_per_kwh=grid_t_per_kwh)


def green_roof_summary(
    roof_area_sqm: float,
    converted_percent: float,
    region: str | None = None,
    grid_t_per_kwh: float | None = None,
) -> dict:
    """Converted area, cooling kWh, sequestration and the carbon those avoid.

    `converted_percent` is clamped to 0–100 so a stray value cannot produce
    an area larger than the roof.
    """
    pct = clamp_percent(converted_percent)
    area = float(roof_area_sqm) * pct / 100.0
    cooling_kwh = area * GREEN_ROOF_COOLING_KWH_PER_SQM_YEAR
    if grid_t_per_kwh is None:
        grid_t_per_kwh = grid_intensity(region)
    grid = float(grid_t_per_kwh)
    sequestration = area * GREEN_ROOF_SEQUESTRATION_T_PER_SQM_YEAR
    cooling_t = cooling_kwh * grid
    return {
        "converted_percent": pct,
        "green_roof_area_sqm": area,
        "sequestration_t_per_year": sequestration,
        "cooling_saving_kwh_per_year": cooling_kwh,
        "cooling_saving_t_per_year": cooling_t,
        "tco2e_per_year": sequestration + cooling_t,
        "grid_t_per_kwh": grid,
    }

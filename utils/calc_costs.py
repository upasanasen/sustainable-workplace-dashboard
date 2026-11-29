"""CAPEX, energy saving and payback maths for the ROI simulator.

Page 2 used to hold this inline, with one weakness worth naming: the scenario
dropdown was decorative. The user picked "Efficiency Pack" or "Full Package"
and nothing changed, because the 0/1 measure flags in scenarios.csv were never
read — CAPEX came from a single hand-set euro-per-sqm number.

`scenario_capex` closes that: each scenario flag selects rows from
cost_catalog.csv, and each row's unit cost multiplies the site column named in
its `basis`, so office-area measures and roof-area measures scale correctly.

The green-roof flag selects the catalogue line. `green_roof_percent` (clamped
to 0–100) scales that line's quantity, and the same percentage adds the
cooling-energy proxy from `calc_emissions` to kWh saved. Sequestration is
reported as tCO2e and is not given a cash value.
"""

from __future__ import annotations

import pandas as pd

from utils import calc_emissions

# European default tariff, euro per kWh. Country tariffs live in
# energy_factors.csv; this remains the fallback the original pages used.
DEFAULT_ELECTRICITY_PRICE_EUR_PER_KWH = 0.25
DEFAULT_BASELINE_KWH_PER_SQM = 120.0
GREEN_ROOF_FLAG = "green_roof"


def capex_breakdown(
    site: pd.Series,
    scenario: pd.Series,
    catalog: pd.DataFrame,
    green_roof_percent: float = 100.0,
) -> pd.DataFrame:
    """One row per measure the scenario switches on, with its cost.

    Measures whose flag is absent or 0 are excluded, so "Baseline" yields an
    empty frame and zero CAPEX rather than a spurious cost. The green-roof
    row is multiplied by `green_roof_percent` / 100.
    """
    percent = calc_emissions.clamp_percent(green_roof_percent)
    rows = []
    for _, measure in catalog.iterrows():
        flag = scenario.get(measure["flag_column"], 0)
        if not bool(int(flag)):
            continue
        basis_column = measure["basis"]
        if basis_column not in site.index:
            raise ValueError(
                f"cost_catalog.csv measure {measure['measure']!r} uses basis "
                f"{basis_column!r}, which is not a column in sites.csv"
            )
        quantity = float(site[basis_column])
        if str(measure["flag_column"]) == GREEN_ROOF_FLAG:
            quantity *= percent / 100.0
        unit_cost = float(measure["unit_cost_eur"])
        rows.append(
            {
                "measure": measure["measure"],
                "basis": basis_column,
                "quantity_sqm": quantity,
                "unit_cost_eur": unit_cost,
                "capex_eur": quantity * unit_cost,
                "lifetime_years": measure.get("lifetime_years"),
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "measure", "basis", "quantity_sqm", "unit_cost_eur",
            "capex_eur", "lifetime_years",
        ],
    )


def scenario_capex(
    site: pd.Series,
    scenario: pd.Series,
    catalog: pd.DataFrame,
    green_roof_percent: float = 100.0,
) -> float:
    breakdown = capex_breakdown(site, scenario, catalog, green_roof_percent)
    return float(breakdown["capex_eur"].sum())


def green_roof_unit_cost(catalog: pd.DataFrame) -> float:
    """€ per m² from the catalogue row flagged `green_roof`, else 0."""
    rows = catalog[catalog["flag_column"] == GREEN_ROOF_FLAG]
    if rows.empty:
        return 0.0
    return float(rows.iloc[0]["unit_cost_eur"])


def green_roof_capex(
    roof_area_sqm: float,
    converted_percent: float,
    unit_cost_eur_per_sqm: float,
) -> float:
    """Catalogue cost of the converted area. Percent is clamped to 0–100."""
    percent = calc_emissions.clamp_percent(converted_percent)
    return float(roof_area_sqm) * percent / 100.0 * float(unit_cost_eur_per_sqm)


def annual_kwh(office_area_sqm: float, kwh_per_sqm: float) -> float:
    return float(office_area_sqm) * float(kwh_per_sqm)


def energy_saved_kwh(baseline_kwh: float, target_kwh: float) -> float:
    """Never negative: a target above baseline is zero saving, not a penalty."""
    return max(0.0, float(baseline_kwh) - float(target_kwh))


def payback_years(capex_eur: float, annual_saving_eur: float) -> float | None:
    """None when payback is undefined, which the caller must handle explicitly.

    Zero CAPEX pays back immediately (0.0); zero saving never pays back (None).
    """
    if float(annual_saving_eur) <= 0:
        return None if float(capex_eur) > 0 else 0.0
    return float(capex_eur) / float(annual_saving_eur)


def roi_summary(
    site: pd.Series,
    scenario: pd.Series,
    catalog: pd.DataFrame,
    baseline_kwh_per_sqm: float = DEFAULT_BASELINE_KWH_PER_SQM,
    target_kwh_per_sqm: float | None = None,
    electricity_price: float | None = None,
    green_roof_percent: float = 100.0,
    grid_t_per_kwh: float | None = None,
) -> dict:
    """Full ROI picture for one site/scenario pair.

    `target_kwh_per_sqm` defaults to the scenario's own target. The tariff and
    grid factor default to the site's country row in energy_factors.csv, then
    its region, then the European default (€0.25/kWh and 0.000233 t/kWh).

    When the scenario switches the green roof on, `green_roof_percent` scales
    that CAPEX line and adds the cooling proxy to kWh, euros and tCO2e.
    """
    factor = calc_emissions.energy_factor(
        country=None if "country" not in site.index else site.get("country"),
        region=None if "region" not in site.index else site.get("region"),
    )
    if electricity_price is None:
        electricity_price = float(factor["electricity_eur_per_kwh"])
    if grid_t_per_kwh is None:
        grid_t_per_kwh = float(factor["grid_t_per_kwh"])

    if target_kwh_per_sqm is None:
        target_kwh_per_sqm = float(scenario["target_kwh_per_sqm"])

    percent = calc_emissions.clamp_percent(green_roof_percent)
    office_area = float(site["office_area_sqm"])
    breakdown = capex_breakdown(site, scenario, catalog, percent)
    capex = float(breakdown["capex_eur"].sum())

    baseline = annual_kwh(office_area, baseline_kwh_per_sqm)
    target = annual_kwh(office_area, target_kwh_per_sqm)
    efficiency_kwh = energy_saved_kwh(baseline, target)

    cooling_kwh = 0.0
    sequestration_t = 0.0
    if bool(int(scenario.get(GREEN_ROOF_FLAG, 0) or 0)):
        roof = calc_emissions.green_roof_summary(
            float(site["roof_area_sqm"]),
            percent,
            grid_t_per_kwh=grid_t_per_kwh,
        )
        cooling_kwh = float(roof["cooling_saving_kwh_per_year"])
        sequestration_t = float(roof["sequestration_t_per_year"])

    saved_kwh = efficiency_kwh + cooling_kwh
    saved_eur = saved_kwh * float(electricity_price)
    tco2e = saved_kwh * float(grid_t_per_kwh) + sequestration_t

    return {
        "capex_eur": capex,
        "capex_breakdown": breakdown,
        "capex_per_sqm": capex / office_area if office_area else 0.0,
        "baseline_kwh": baseline,
        "target_kwh": target,
        "efficiency_kwh_saved": efficiency_kwh,
        "green_roof_kwh_saved": cooling_kwh,
        "green_roof_sequestration_t": sequestration_t,
        "green_roof_percent": percent,
        "annual_kwh_saved": saved_kwh,
        "annual_eur_saved": saved_eur,
        "annual_tco2e_avoided": tco2e,
        "payback_years": payback_years(capex, saved_eur),
        "electricity_price": float(electricity_price),
        "grid_t_per_kwh": float(grid_t_per_kwh),
        "factor": factor,
    }

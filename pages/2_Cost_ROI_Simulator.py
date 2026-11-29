import streamlit as st

from ui.uploads import (
    adopt_widget_value,
    energy_factor,
    load_cost_catalog,
    load_scenarios,
    load_sites,
    render_upload_panel,
)
from utils import calc_costs, calc_emissions

render_upload_panel()

st.title("Cost & ROI Simulator")

sites = load_sites()
scenarios = load_scenarios()
catalog = load_cost_catalog()

if sites.empty or scenarios.empty:
    st.warning(
        "Sites and scenarios each need at least one row. "
        "Revert the upload in the sidebar, or replace the file."
    )
    st.stop()

st.subheader("Select Site and Scenario")

col1, col2 = st.columns(2)
site_choice = col1.selectbox("Site", sites["site"].tolist(), key="roi_site")
scenario_choice = col2.selectbox(
    "Scenario", scenarios["scenario"].tolist(), key="roi_scenario"
)

site = sites[sites["site"] == site_choice].iloc[0]
scenario = scenarios[scenarios["scenario"] == scenario_choice].iloc[0]
factor = energy_factor(site["country"], site["region"])

adopt_widget_value(
    "roi_target_kwh",
    f"scenario:{scenario_choice}",
    float(scenario["target_kwh_per_sqm"]),
)
adopt_widget_value(
    "roi_electricity_price",
    f"site:{site_choice}",
    float(factor["electricity_eur_per_kwh"]),
)

st.divider()
st.subheader("Assumptions (editable)")

colA, colB, colC = st.columns(3)
baseline_kwh_per_sqm = colA.number_input(
    "Baseline kWh per sqm (annual)",
    min_value=0.0,
    value=float(calc_costs.DEFAULT_BASELINE_KWH_PER_SQM),
    key="roi_baseline_kwh",
)
target_kwh_per_sqm = colB.number_input(
    "Target kWh per sqm (annual)",
    min_value=0.0,
    key="roi_target_kwh",
    help="Restored from the selected scenario in data/scenarios.csv whenever the scenario changes.",
)
electricity_price = colC.number_input(
    "Electricity price (€ per kWh)",
    min_value=0.0,
    step=0.001,
    format="%.3f",
    key="roi_electricity_price",
    help="Restored from the site's country tariff whenever the site changes.",
)

green_roof_percent = st.slider(
    "Green roof coverage (% of roof)",
    min_value=0,
    max_value=100,
    value=50,
    key="green_roof_percent",
)
roof_on = bool(int(scenario["green_roof"]))
if roof_on:
    st.caption(
        "Coverage scales the green-roof line in the cost catalogue and adds the "
        f"cooling proxy ({calc_emissions.GREEN_ROOF_COOLING_KWH_PER_SQM_YEAR:.0f} kWh "
        "per m² per year) to energy saved. The same slider is on the carbon page."
    )
else:
    st.caption(
        "This scenario leaves the green roof off, so coverage does not change CAPEX "
        "or energy. Choose Efficiency + Green Roof or Full Package to include it. "
        "The carbon page still prices the roof as a what-if at this coverage."
    )

result = calc_costs.roi_summary(
    site=site,
    scenario=scenario,
    catalog=catalog,
    baseline_kwh_per_sqm=baseline_kwh_per_sqm,
    target_kwh_per_sqm=target_kwh_per_sqm,
    electricity_price=electricity_price,
    green_roof_percent=green_roof_percent,
    grid_t_per_kwh=float(factor["grid_t_per_kwh"]),
)

st.caption(calc_emissions.describe_price(factor))
st.caption(calc_emissions.describe_grid(factor))
if abs(float(electricity_price) - float(factor["electricity_eur_per_kwh"])) > 1e-9:
    st.caption("The electricity price has been edited and differs from the site default above.")

st.divider()
st.subheader("Results")

c1, c2, c3 = st.columns(3)
c1.metric("Total CAPEX (€)", f"{result['capex_eur']:,.0f}")
c2.metric("Annual Energy Saved (kWh)", f"{result['annual_kwh_saved']:,.0f}")
c3.metric("Annual Cost Saved (€)", f"{result['annual_eur_saved']:,.0f}")

c4, c5, c6 = st.columns(3)
c4.metric("CO₂e Avoided (t/year)", f"{result['annual_tco2e_avoided']:,.2f}")
c5.metric("Of which cooling (kWh)", f"{result['green_roof_kwh_saved']:,.0f}")
c6.metric(
    "Green roof sequestration (t/year)",
    f"{result['green_roof_sequestration_t']:,.2f}",
)

payback = result["payback_years"]
if payback is None:
    st.warning(
        "Payback cannot be calculated: this scenario has CAPEX but no modelled "
        "energy saving. Lower the target kWh per sqm, or pick a scenario that "
        "includes efficiency measures."
    )
elif payback == 0:
    st.info("No CAPEX in this scenario, so there is nothing to pay back.")
else:
    st.success(f"Estimated Payback Period: **{payback:.1f} years**")

efficiency_kwh = result["efficiency_kwh_saved"]
europe_price = calc_costs.DEFAULT_ELECTRICITY_PRICE_EUR_PER_KWH
if efficiency_kwh > 0 and abs(float(electricity_price) - europe_price) > 1e-9:
    st.caption(
        f"Efficiency saving is {efficiency_kwh:,.0f} kWh/year before the green-roof "
        f"cooling proxy. At the European default tariff of €{europe_price:.2f}/kWh "
        f"that slice would be worth €{efficiency_kwh * europe_price:,.0f}/year."
    )

st.divider()
st.subheader("What drives the CAPEX")

breakdown = result["capex_breakdown"]
if breakdown.empty:
    st.info(
        f"**{scenario_choice}** switches on no improvement measures, so CAPEX is €0. "
        "This is the do-nothing comparator."
    )
else:
    st.caption(
        "Each measure comes from `data/cost_catalog.csv`, selected by the 0/1 flags "
        "on this scenario in `data/scenarios.csv`. Office measures use office area. "
        "The green-roof line uses roof area times the coverage slider."
    )
    st.dataframe(
        breakdown.rename(
            columns={
                "measure": "Measure",
                "basis": "Cost basis",
                "quantity_sqm": "Quantity (sqm)",
                "unit_cost_eur": "Unit cost (€/sqm)",
                "capex_eur": "CAPEX (€)",
                "lifetime_years": "Lifetime (years)",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(f"Blended CAPEX: €{result['capex_per_sqm']:,.0f} per sqm of office area.")

st.caption(
    "Illustrative unit costs. Replace `data/cost_catalog.csv` with tendered rates, "
    "or upload a catalogue from the sidebar, to turn this into a live business case. "
    "Sequestration is reported as tCO₂e and is not given a cash value."
)

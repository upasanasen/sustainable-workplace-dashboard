import matplotlib.pyplot as plt
import streamlit as st

from ui.uploads import (
    energy_factor,
    load_cost_catalog,
    load_sites,
    render_upload_panel,
)
from utils import calc_costs, calc_emissions

render_upload_panel()

st.title("Carbon Impact & Rooftop Garden Potential")

sites = load_sites()
catalog = load_cost_catalog()

if sites.empty:
    st.warning(
        "The site list has no rows. Revert the upload in the sidebar, or replace the file."
    )
    st.stop()

site_choice = st.selectbox("Select Site", sites["site"].tolist(), key="carbon_site")
site = sites[sites["site"] == site_choice].iloc[0]

office_area = float(site["office_area_sqm"])
roof_area = float(site["roof_area_sqm"])
factor = energy_factor(site["country"], site["region"])
grid = float(factor["grid_t_per_kwh"])
price = float(factor["electricity_eur_per_kwh"])

col1, col2 = st.columns(2)
baseline_kwh_per_sqm = col1.number_input(
    "Baseline Energy Use (kWh per sqm)", min_value=0.0, value=120.0, key="carbon_baseline"
)
target_kwh_per_sqm = col2.number_input(
    "Target Energy Use (kWh per sqm)", min_value=0.0, value=80.0, key="carbon_target"
)

baseline_energy = calc_costs.annual_kwh(office_area, baseline_kwh_per_sqm)
target_energy = calc_costs.annual_kwh(office_area, target_kwh_per_sqm)
efficiency_saved = calc_costs.energy_saved_kwh(baseline_energy, target_energy)
efficiency_t = calc_emissions.emissions_saved_t(
    baseline_energy, target_energy, grid_t_per_kwh=grid
)

st.subheader("Energy Impact")
c1, c2, c3 = st.columns(3)
c1.metric("Baseline Energy (kWh)", f"{baseline_energy:,.0f}")
c2.metric("Target Energy (kWh)", f"{target_energy:,.0f}")
c3.metric("Efficiency Saving (kWh)", f"{efficiency_saved:,.0f}")

st.subheader("Carbon Reduction")
c1, c2 = st.columns(2)
c1.metric("Efficiency CO₂e Reduction (t/year)", f"{efficiency_t:,.2f}")
c2.metric(f"Grid Factor — {factor['name']} (t CO₂e/kWh)", f"{grid:.6f}")
st.caption(calc_emissions.describe_grid(factor))
st.caption(calc_emissions.describe_price(factor))
st.caption(
    "Country rows win over region rows. A site with no country row uses its region, "
    "then the European default of "
    f"{calc_emissions.DEFAULT_GRID_INTENSITY_T_PER_KWH:.6f} t CO₂e/kWh and "
    f"€{calc_costs.DEFAULT_ELECTRICITY_PRICE_EUR_PER_KWH:.2f}/kWh. "
    "Ember figures are lifecycle intensities of generation. The New York factor is "
    "an EPA eGRID combustion rate. These rank options; a market-based Scope 2 "
    "inventory needs supplier-specific factors."
)

europe_grid = calc_emissions.DEFAULT_GRID_INTENSITY_T_PER_KWH
if efficiency_saved > 0 and abs(grid - europe_grid) > 1e-12:
    europe_t = efficiency_saved * europe_grid
    st.caption(
        f"At the European default factor of {europe_grid:.6f} t CO₂e/kWh the same "
        f"efficiency saving would be {europe_t:,.2f} t CO₂e/year."
    )

st.subheader("Rooftop Garden Potential")
st.caption(
    "Coverage is clamped to 0–100%. It scales three proxies: catalogue CAPEX "
    f"(€{calc_costs.green_roof_unit_cost(catalog):,.0f}/m² in the bundled catalogue), "
    f"cooling energy avoided ({calc_emissions.GREEN_ROOF_COOLING_KWH_PER_SQM_YEAR:.0f} kWh "
    "per m² per year) and sequestration "
    f"({calc_emissions.GREEN_ROOF_SEQUESTRATION_T_PER_SQM_YEAR * 1000:.1f} kg CO₂e "
    "per m² per year). Cooling is valued at this site's tariff and grid factor. "
    "The same slider feeds the ROI page when the scenario includes a green roof."
)
green_roof_percent = st.slider(
    "Percent of roof converted to green roof",
    min_value=0,
    max_value=100,
    value=50,
    key="green_roof_percent",
)
roof = calc_emissions.green_roof_summary(
    roof_area, green_roof_percent, grid_t_per_kwh=grid
)
roof_capex = calc_costs.green_roof_capex(
    roof_area, green_roof_percent, calc_costs.green_roof_unit_cost(catalog)
)
total_kwh_saved = efficiency_saved + roof["cooling_saving_kwh_per_year"]
total_t = efficiency_t + roof["tco2e_per_year"]

c1, c2, c3 = st.columns(3)
c1.metric("Green Roof Area (sqm)", f"{roof['green_roof_area_sqm']:,.0f}")
c2.metric("Green Roof CAPEX (€)", f"{roof_capex:,.0f}")
c3.metric("Cooling Saving (kWh/year)", f"{roof['cooling_saving_kwh_per_year']:,.0f}")

c4, c5, c6 = st.columns(3)
c4.metric("Sequestration (t CO₂e/year)", f"{roof['sequestration_t_per_year']:,.2f}")
c5.metric("Total Energy Saved (kWh)", f"{total_kwh_saved:,.0f}")
c6.metric("Total CO₂e Avoided (t/year)", f"{total_t:,.2f}")
st.caption(
    f"Cooling load avoided is worth about €{roof['cooling_saving_kwh_per_year'] * price:,.0f}/year "
    f"at this site's tariff and {roof['cooling_saving_t_per_year']:,.2f} t CO₂e/year "
    "at its grid factor. Sequestration is added to tCO₂e and is not priced."
)

st.subheader("Energy Comparison Chart")
after_roof = max(0.0, target_energy - roof["cooling_saving_kwh_per_year"])
fig, ax = plt.subplots()
ax.bar(
    ["Baseline", "Efficiency target", "After green roof"],
    [baseline_energy, target_energy, after_roof],
)
ax.set_ylabel("Energy Use (kWh)")
ax.set_title(f"Annual Energy Consumption — {site_choice}")
st.pyplot(fig)
plt.close(fig)

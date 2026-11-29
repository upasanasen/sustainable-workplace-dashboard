import streamlit as st

from ui.uploads import energy_factor, load_sites, render_upload_panel

st.set_page_config(
    page_title="Sustainable Workplace Transformation Program Dashboard",
    page_icon="🏢",
    layout="wide",
)

render_upload_panel()

st.title("🏢 Sustainable Workplace Transformation Program Dashboard")

sites = load_sites()

st.markdown(
    """
### What this project is
A portfolio-grade **workplace transformation program** prototype that demonstrates:

- **Budget & ROI simulation** (CAPEX from a measure catalogue, energy savings, payback)
- **Carbon impact screening** (country grid factors and tariffs, rooftop garden proxies)
- **Procurement & vendor scorecards** (lead time, quality and certification, with the components exposed)
- **Program governance** (RAID log and change control)
- **Design standards compliance** across sites

Use the **sidebar pages** to explore each module. **Upload program data** in the sidebar replaces a bundled CSV for this session.
"""
)

st.subheader(f"Portfolio: {len(sites)} sites")
st.markdown(
    "The bundled portfolio is five offices — Barcelona, Stockholm, London, "
    "New York and Singapore. The table below is whatever `sites.csv` (or an "
    "upload) currently holds."
)
portfolio = sites.copy()
portfolio["tariff_eur_per_kwh"] = portfolio.apply(
    lambda row: energy_factor(row["country"], row["region"])["electricity_eur_per_kwh"],
    axis=1,
)
portfolio["grid_t_per_kwh"] = portfolio.apply(
    lambda row: energy_factor(row["country"], row["region"])["grid_t_per_kwh"],
    axis=1,
)
show = portfolio[
    ["site", "country", "region", "employees", "office_area_sqm",
     "tariff_eur_per_kwh", "grid_t_per_kwh"]
].rename(
    columns={
        "site": "Site",
        "country": "Country",
        "region": "Region",
        "employees": "Employees",
        "office_area_sqm": "Office area (sqm)",
        "tariff_eur_per_kwh": "Tariff (€/kWh)",
        "grid_t_per_kwh": "Grid factor (t CO₂e/kWh)",
    }
)
st.dataframe(
    show.style.format({
        "Tariff (€/kWh)": "{:.3f}",
        "Grid factor (t CO₂e/kWh)": "{:.6f}",
    }),
    width="stretch",
    hide_index=True,
)

st.info(
    "Figures are computed from the CSVs in `data/` by the modules in `utils/`. "
    "An upload in the sidebar overrides a bundled file for this session. "
    "Country tariffs and grid factors, with source and year, are on the "
    "executive summary and on the cost and carbon pages. Where a country is "
    "missing, the European default applies (€0.25/kWh and 0.000233 t CO₂e/kWh)."
)

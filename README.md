# Sustainable Workplace Transformation Program Dashboard

## Overview
A portfolio-grade Streamlit dashboard for a five-site workplace transformation program: Barcelona, Stockholm, London, New York and Singapore. The tool brings together sustainability metrics, ROI modelling, procurement evaluation, governance tracking, and compliance monitoring into one decision-support interface.

The bundled portfolio is those five offices. Uploading a replacement `sites.csv` from the sidebar retargets the dashboard at a different set of offices for the session.

## Features
- Executive portfolio overview, with country electricity tariffs and grid factors
- Multi-site office map
- Cost and ROI simulation driven by the scenario and the site
- Carbon and green roof analysis, including a coverage slider that changes CAPEX, kWh and tCO₂e
- Governance and risk tracking
- Procurement vendor evaluation, filtered by the site's region
- Standards and compliance monitoring, filtered by site
- In-app CSV/XLSX upload that overrides the bundled files for the session

## How it fits together

Pages render; they do not calculate. Every number comes from a CSV in `data/`
by way of a module in `utils/`. An upload stored in session state is passed
into the same loaders, so the arithmetic does not care whether a table was
bundled or uploaded.

```
data/*.csv          the inputs — sites, scenarios, unit costs, tariffs,
                    vendors, RAID log, change log, standards and per-site status
utils/io.py         loaders and upload validation, with the columns each file guarantees
utils/calc_costs.py CAPEX from the measure catalogue, savings, payback, green-roof quantity
utils/calc_emissions.py  country and region tariffs and grid factors, green-roof proxies
utils/scoring.py    vendor lead-time scoring, region filter, compliance rates, RAG, risk
ui/uploads.py       sidebar upload panel and the session-state override
pages/*.py          layout and widgets only
```

`utils/` imports no Streamlit, which is what makes it testable without a
browser.

### What each data file drives

| File | Drives |
|---|---|
| `sites.csv` | Portfolio metrics, the map, every per-site selector. `country` picks the tariff and grid factor |
| `scenarios.csv` | Which measures a scenario switches on, and its energy target |
| `cost_catalog.csv` | Unit cost per measure; `flag_column` joins to `scenarios.csv`, `basis` names the site area it multiplies |
| `energy_factors.csv` | Electricity price (€/kWh) and grid factor (t CO₂e/kWh) by country and by region, each with source, year and boundary |
| `vendors.csv` | Procurement shortlist, KPIs and scorecard |
| `raid_log.csv` | Risks, Assumptions, Issues, Dependencies, with severity |
| `change_log.csv` | Change control, net CAPEX and schedule impact |
| `standards_checklist.csv` | The controls being tracked |
| `site_standards_status.csv` | Status of each control at each site |

### Tariffs and grid factors

A site uses its **country** row when `energy_factors.csv` has one, otherwise its **region** row, otherwise the **Europe** region row. That European row keeps the original dashboard defaults: **€0.25/kWh** and **0.000233 t CO₂e/kWh**. The cost and carbon pages name the source and the year next to the figure.

Country prices and factors in the bundled file are planning values drawn from public series (Eurostat, DESNZ, EIA, SP Group / EMA, Ember, US EPA eGRID), converted to euro where needed at the rate stated in the source text. Ember figures are lifecycle intensities. The New York grid factor is an eGRID combustion rate for NYC/Westchester. They are there to rank options.

### Green roof proxy

The coverage slider is clamped to 0–100%. It scales three things:

| Effect | Proxy |
|---|---|
| CAPEX | Converted roof area × the green-roof unit cost in `cost_catalog.csv` (€120/m² in the bundled catalogue) |
| Cooling energy | 7 kWh per m² of converted roof per year |
| Sequestration | 0.5 kg CO₂e per m² per year |

Cooling kWh is valued at the site tariff and counted at the site grid factor. Sequestration is reported as tCO₂e and is not given a cash value. On the ROI page the catalogue line is included only when the scenario switches the green roof on; the carbon page always prices the coverage as a what-if. Both pages share the slider.

7 kWh/m²·year sits in the low end of published extensive-roof cooling savings (a few to a few tens of kWh/m²·year, depending on climate). One number is used for every site so the slider stays transparent. It is not a building simulation.

### Vendor scorecard

The scorecard weights are lead time / delivery, quality and sustainability. Lead time scores `1 − min(weeks / 20, 1)`. The register has no price field, so that weight is not called cost.

### Upload program data

The sidebar panel accepts one CSV or XLSX at a time. The file is kept only when every required column is present and numeric columns parse as numbers. The frame lives in `st.session_state` and overrides the bundled CSV until you revert. Nothing is written back to the repository.

## Pages
1. **Executive Summary** — portfolio totals, regional breakdown, tariffs and grid factors with sources, site map
2. **Cost & ROI Simulator** — scenario-driven CAPEX, a target kWh taken from the scenario, a country tariff, green-roof coverage, savings and payback
3. **Carbon & Green Roof** — efficiency savings plus the green-roof proxy, using the site's grid factor
4. **Governance & PM** — RAID log with impact × likelihood severity, plus change control
5. **Procurement & Vendors** — shortlist filtered by the site's region, KPIs, and a weighted scorecard
6. **Standards & Compliance** — per-site register, completion rate and RAG status

## Tests

```
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

`tests/test_data_layer.py` covers `utils/` directly — payback edge cases, the
green-roof clamp and its effect on CAPEX, kWh and tCO₂e, country tariffs versus
the European default, weight normalisation, RAG and risk boundaries, upload
validation, and referential checks that every `cost_catalog.csv` row names a
real scenario flag and a real site column. `tests/test_pages.py` renders every
page headlessly through Streamlit's `AppTest` and checks that the scenario,
site and green-roof controls change what is displayed.

GitHub Actions (`.github/workflows/tests.yml`) runs that suite on Python 3.12
for every push and pull request.

## Live Demo
https://sustainable-workplace-dashboard.streamlit.app/

The hosted app tracks the default branch. Until this work is merged it still
serves the earlier build.

## Repository
https://github.com/upasanasen/sustainable-workplace-dashboard

## Run Locally

Python 3.12. Dependencies are pinned in `requirements.txt`.

```
pip install -r requirements.txt
streamlit run app.py
```

Figures are illustrative: unit costs, emission factors, vendor ratings and
compliance status are plausible placeholders, not a real programme. The grid
factors are location-based planning values, adequate for comparing options
and not a Scope 2 inventory.

## Screenshots
### Executive Overview
![Executive Overview](assets/dashboard_overview.png)

### Site Portfolio Map
![Site Map](assets/site_map.png)

### Cost ROI Simulator
![ROI Simulator](assets/roi_simulator.png)

### Carbon Green Roof Analysis
![Carbon GreenRoof](assets/carbon_greenroof.png)

### Procurement Vendor Evaluation
![Procurement Vendors](assets/procurement_vendors.png)

### Compliance Dashboard
![Compliance Dashboard](assets/compliance_dashboard.png)

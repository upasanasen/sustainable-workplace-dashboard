"""Headless smoke tests: every page must render without raising.

Uses Streamlit's own AppTest, so these exercise the real scripts — including the
utils imports and the data loads — without a browser.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [ROOT / "app.py"] + sorted((ROOT / "pages").glob("*.py"))


def _metric(at, label):
    for metric in at.metric:
        if metric.label == label:
            return metric.value
    raise AssertionError(f"{label!r} not in {[m.label for m in at.metric]}")


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_page_renders_without_exception(script):
    at = AppTest.from_file(str(script), default_timeout=60).run()
    assert not at.exception, f"{script.name} raised: {at.exception}"
    labels = [expander.label for expander in at.sidebar.expander]
    assert "Upload program data" in labels, f"{script.name} has no upload panel"


def test_roi_page_reacts_to_the_scenario_selector():
    """The scenario dropdown used to be decorative; CAPEX and the kWh target must respond."""
    at = AppTest.from_file(
        str(ROOT / "pages" / "2_Cost_ROI_Simulator.py"), default_timeout=60
    ).run()
    assert not at.exception

    at.selectbox(key="roi_scenario").select("Baseline").run()
    assert not at.exception
    baseline_capex = _metric(at, "Total CAPEX (€)")
    assert at.number_input(key="roi_target_kwh").value == pytest.approx(120)
    assert baseline_capex == "0"

    at.selectbox(key="roi_scenario").select("Full Package").run()
    assert not at.exception
    assert at.number_input(key="roi_target_kwh").value == pytest.approx(80)
    assert _metric(at, "Total CAPEX (€)") != baseline_capex


def test_roi_site_changes_the_tariff():
    at = AppTest.from_file(
        str(ROOT / "pages" / "2_Cost_ROI_Simulator.py"), default_timeout=60
    ).run()
    at.selectbox(key="roi_site").select("Stockholm Office").run()
    sweden = at.number_input(key="roi_electricity_price").value
    at.selectbox(key="roi_site").select("Singapore Office").run()
    singapore = at.number_input(key="roi_electricity_price").value
    assert float(sweden) != float(singapore)


def test_roi_green_roof_slider_changes_capex_when_the_measure_is_on():
    at = AppTest.from_file(
        str(ROOT / "pages" / "2_Cost_ROI_Simulator.py"), default_timeout=60
    ).run()
    at.selectbox(key="roi_scenario").select("Efficiency + Green Roof").run()
    at.slider(key="green_roof_percent").set_value(0).run()
    uncovered = _metric(at, "Total CAPEX (€)")
    at.slider(key="green_roof_percent").set_value(100).run()
    covered = _metric(at, "Total CAPEX (€)")
    assert uncovered != covered
    assert _metric(at, "Of which cooling (kWh)") != "0"


def test_carbon_slider_changes_capex_energy_and_carbon():
    at = AppTest.from_file(
        str(ROOT / "pages" / "3_Carbon_GreenRoof.py"), default_timeout=60
    ).run()
    assert not at.exception
    text = " ".join(caption.value for caption in at.caption)
    assert "Year" in text

    at.slider(key="green_roof_percent").set_value(0).run()
    zero_capex = _metric(at, "Green Roof CAPEX (€)")
    zero_kwh = _metric(at, "Cooling Saving (kWh/year)")
    zero_carbon = _metric(at, "Total CO₂e Avoided (t/year)")

    at.slider(key="green_roof_percent").set_value(100).run()
    assert _metric(at, "Green Roof CAPEX (€)") != zero_capex
    assert _metric(at, "Cooling Saving (kWh/year)") != zero_kwh
    assert _metric(at, "Total CO₂e Avoided (t/year)") != zero_carbon


def test_carbon_site_changes_the_grid_factor_label():
    at = AppTest.from_file(
        str(ROOT / "pages" / "3_Carbon_GreenRoof.py"), default_timeout=60
    ).run()
    at.selectbox(key="carbon_site").select("Stockholm Office").run()
    sweden = _metric(at, "Grid Factor — Sweden (t CO₂e/kWh)")
    at.selectbox(key="carbon_site").select("Singapore Office").run()
    singapore = _metric(at, "Grid Factor — Singapore (t CO₂e/kWh)")
    assert sweden != singapore


def test_compliance_page_reacts_to_the_site_selector():
    """The site selector used to be read but never applied."""
    at = AppTest.from_file(
        str(ROOT / "pages" / "6_Standards_Compliance.py"), default_timeout=60
    ).run()
    assert not at.exception

    at.selectbox(key="compliance_site").select("All Sites").run()
    all_controls = _metric(at, "Controls")

    at.selectbox(key="compliance_site").select("Stockholm Office").run()
    one_site_controls = _metric(at, "Controls")

    assert all_controls != one_site_controls
    assert one_site_controls == "6"


def test_procurement_site_filter_changes_the_shortlist():
    at = AppTest.from_file(
        str(ROOT / "pages" / "5_Procurement_Vendors.py"), default_timeout=60
    ).run()
    assert not at.exception
    at.selectbox(key="vendor_site").select("All Sites").run()
    everyone = _metric(at, "Vendors in View")
    at.selectbox(key="vendor_site").select("Singapore Office").run()
    singapore = _metric(at, "Vendors in View")
    assert everyone != singapore
    assert "Lead time / delivery weight" in [slider.label for slider in at.slider]

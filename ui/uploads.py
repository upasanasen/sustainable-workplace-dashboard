"""Sidebar upload panel and session-scoped loaders.

`utils/` imports no Streamlit. This module is the place that reads
`st.session_state` and passes those frames to the loaders as `source`, so an
uploaded table overrides the bundled CSV until the session reverts it.
"""

from __future__ import annotations

import streamlit as st

from utils import calc_emissions, io

SESSION_KEY = "program_uploads"

DATASET_LABELS = {
    "sites.csv": "Sites",
    "scenarios.csv": "Scenarios",
    "cost_catalog.csv": "Cost catalogue",
    "vendors.csv": "Vendors",
    "raid_log.csv": "RAID log",
    "change_log.csv": "Change log",
    "standards_checklist.csv": "Standards checklist",
    "site_standards_status.csv": "Site standards status",
    "energy_factors.csv": "Electricity prices and grid factors",
}


def overrides() -> dict:
    return st.session_state.setdefault(SESSION_KEY, {})


def adopt_widget_value(widget_key: str, token: str, default) -> None:
    """Point a widget at `default` when `token` changes.

    Call before the widget is created. Streamlit applies `value=` only the
    first time a widget appears, so a new scenario would otherwise leave the
    previous target kWh on screen.
    """
    marker = f"_{widget_key}_token"
    if st.session_state.get(marker) != token:
        st.session_state[marker] = token
        st.session_state[widget_key] = default


def render_upload_panel() -> None:
    """Validate a CSV/XLSX and keep it in session state, or revert to bundled files.

    Render this before any loader call. A later exception still leaves the
    panel on screen, so a bad upload can be reverted.
    """
    with st.sidebar.expander("Upload program data", expanded=False):
        st.caption(
            "CSV or XLSX replaces one bundled file for this browser session. "
            "Required columns are checked before the file is kept. Nothing is "
            "written back to the repository."
        )
        dataset = st.selectbox(
            "Dataset",
            list(DATASET_LABELS),
            format_func=lambda key: DATASET_LABELS[key],
            key="upload_dataset",
        )
        st.caption(
            "Required columns: " + ", ".join(io.TABLE_REQUIREMENTS[dataset])
        )
        uploaded = st.file_uploader(
            "CSV or XLSX file",
            type=["csv", "xlsx"],
            key="upload_program_file",
        )
        if st.button("Use this file", key="upload_apply"):
            if uploaded is None:
                st.error("Choose a CSV or XLSX file first.")
            else:
                try:
                    frame = io.parse_upload(
                        dataset, uploaded.getvalue(), uploaded.name
                    )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    overrides()[dataset] = frame
                    st.success(
                        f"Using {len(frame)} uploaded row(s) for {dataset}."
                    )
        current = overrides()
        if current:
            st.markdown("**Overriding bundled data**")
            for name, frame in current.items():
                label = DATASET_LABELS.get(name, name)
                st.write(f"{label}: {len(frame)} rows")
            if st.button("Revert to bundled data", key="upload_revert"):
                current.clear()
                st.rerun()


def load_sites():
    return io.load_sites(source=overrides())


def load_scenarios():
    return io.load_scenarios(source=overrides())


def load_cost_catalog():
    return io.load_cost_catalog(source=overrides())


def load_vendors():
    return io.load_vendors(source=overrides())


def load_raid_log():
    return io.load_raid_log(source=overrides())


def load_change_log():
    return io.load_change_log(source=overrides())


def compliance_register(site: str | None = None):
    return io.compliance_register(site, source=overrides())


def energy_factor(country, region):
    return calc_emissions.energy_factor(country, region, source=overrides())

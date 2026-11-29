import streamlit as st

from ui.uploads import load_sites, load_vendors, render_upload_panel
from utils import scoring

render_upload_panel()

st.title("Procurement & Vendor Dashboard")

sites = load_sites()
vendors = load_vendors()

if vendors.empty:
    st.warning(
        "The vendor register has no rows. Revert the upload in the sidebar, or replace the file."
    )
    st.stop()

st.subheader("Select Context")
colA, colB = st.columns(2)
site_choice = colA.selectbox(
    "Site (optional)",
    ["All Sites"] + sites["site"].tolist(),
    key="vendor_site",
)
category_filter = colB.selectbox(
    "Vendor Category",
    ["All"] + sorted(vendors["category"].unique().tolist()),
    key="vendor_category",
)

if site_choice == "All Sites":
    visible = scoring.vendors_for_region(vendors, None)
    st.caption("All Sites shows the whole vendor register.")
else:
    region = sites.loc[sites["site"] == site_choice, "region"].iloc[0]
    visible = scoring.vendors_for_region(vendors, region)
    st.caption(
        f"{site_choice} is in {region}. The shortlist keeps vendors tagged for "
        "that region, plus Global. Vendors tagged only for other regions drop out."
    )

st.divider()

filtered = visible.copy()
if category_filter != "All":
    filtered = filtered[filtered["category"] == category_filter]

st.subheader("Vendor Portfolio KPIs")
c1, c2, c3, c4 = st.columns(4)
if filtered.empty:
    c1.metric("Vendors in View", "0")
    c2.metric("Avg Rating", "—")
    c3.metric("Avg Lead Time (weeks)", "—")
    c4.metric("High Risk Vendors", "0")
    st.info("No vendors in this view.")
else:
    c1.metric("Vendors in View", f"{len(filtered)}")
    c2.metric("Avg Rating", f"{filtered['rating'].mean():.2f}")
    c3.metric("Avg Lead Time (weeks)", f"{filtered['lead_time_weeks'].mean():.1f}")
    c4.metric("High Risk Vendors", f"{int((filtered['risk'] == 'High').sum())}")

st.divider()
st.subheader("Vendor Shortlist")
shortlist = filtered.copy()
shortlist["risk_rank"] = shortlist["risk"].map(scoring.RISK_RANK)
st.dataframe(
    shortlist.sort_values(["risk_rank", "rating"], ascending=[True, False]).drop(
        columns=["risk_rank"]
    ),
    width="stretch",
    hide_index=True,
)

st.divider()
st.subheader("Vendor Scorecard")
st.caption(
    "The first weight is lead time, not price. Score = "
    f"1 − min(lead time / {scoring.LEAD_TIME_CEILING_WEEKS:.0f} weeks, 1). "
    "vendors.csv has no cost field, so the weight is not labelled cost."
)

pool = filtered if not filtered.empty else vendors
score_col1, score_col2 = st.columns(2)
pick_vendor = score_col1.selectbox(
    "Select vendor to score", pool["vendor"].tolist(), key="vendor_pick"
)
weight_lead = score_col2.slider("Lead time / delivery weight", 0, 100, 35)
weight_quality = st.slider("Quality Weight", 0, 100, 35)
weight_sustain = st.slider("Sustainability Weight", 0, 100, 30)

vrow = vendors[vendors["vendor"] == pick_vendor].iloc[0]
result = scoring.vendor_score(vrow, weight_lead, weight_quality, weight_sustain)

if result is None:
    st.warning("Set at least one weight above 0.")
else:
    st.success(f"Vendor Score (0–1): **{result['total']:.2f}**")
    c1, c2, c3 = st.columns(3)
    c1.metric(
        "Lead time / delivery",
        f"{result['lead_time_score']:.2f}",
        f"weight {result['weights']['lead_time']:.0%}",
    )
    c2.metric(
        "Quality / rating",
        f"{result['quality_score']:.2f}",
        f"weight {result['weights']['quality']:.0%}",
    )
    c3.metric(
        "Sustainability",
        f"{result['sustainability_score']:.2f}",
        f"weight {result['weights']['sustainability']:.0%}",
    )
    st.caption(
        f"Lead time scores 0 at {scoring.LEAD_TIME_CEILING_WEEKS:.0f} weeks or more. "
        f"Sustainability credits holders of {scoring.SUSTAINABILITY_CERT}. "
        "Weights are normalised to sum to 1, so only their ratio matters."
    )

st.caption(
    "Demo criteria for portfolio presentation. Replace the weights and the "
    "scoring in `utils/scoring.py` with real procurement criteria before use."
)

"""Read bounded Spark output aggregates; never load the raw dataset into the UI."""
import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="SmartCity Spark", page_icon="🏙️", layout="wide")
st.markdown("""<style>
.stApp {background:#0b1220;color:#e7edf7}
[data-testid="stMetric"] {background:#152137;padding:18px;border-radius:12px;border:1px solid #253754}
.block-container {padding-top:2rem;max-width:1400px}
</style>""", unsafe_allow_html=True)
st.caption("URBAN INTELLIGENCE / APACHE SPARK")
st.title("SmartCity Spark")
st.write("Explore urban complaints and the time taken to close them.")

root = Path(__file__).resolve().parent
choices = sorted(p.parent for p in (root / "outputs").glob("*/run.json"))
if not choices:
    st.info("No completed pipeline run yet. Generate the demo and run the pipeline first.")
    st.code("python -m smartcity.data demo\npython -m smartcity.pipeline")
    st.stop()
selected = st.sidebar.selectbox("Completed dataset", choices, index=len(choices) - 1, format_func=lambda p: p.name)


def load(name):
    return json.loads((selected / f"{name}.json").read_text(encoding="utf-8"))


run, summary, metrics = load("run"), load("summary"), load("metrics")
synthetic = run["source"].get("synthetic")
if synthetic is True:
    st.warning("SYNTHETIC DEMO — These records and model results are for demonstration. They are not findings about NYC.")
elif synthetic is None:
    st.warning("User-supplied data — provenance has not been verified.")
else:
    st.success("NYC Open Data · downloaded observations")
st.sidebar.caption(f"Spark {run['spark_version']} · {run['master']}")
st.sidebar.write(f"Snapshot: {run['as_of']}")
st.sidebar.write(f"Training cutoff: {run['cutoff']}")
st.sidebar.caption(f"Observed requests: {summary.get('first_request', 'Unknown')} to {summary.get('last_request', 'Unknown')}")
if run["source"].get("truncated"):
    st.sidebar.warning("Download reached its row cap. This run covers the earliest requests in the selected range.")
st.sidebar.caption("Charts use full-run aggregates. Map coordinates are rounded to approximately 1 km cells.")
cols = st.columns(4)
cols[0].metric("Service requests", f"{summary['requests']:,}")
cols[1].metric("Valid closed requests", f"{summary['closed_with_valid_duration']:,}")
median = summary["median_resolution_hours"]
cols[2].metric("Median closure time", f"{median:.1f} h" if median is not None else "N/A")
cols[3].metric("Model MAE", f"{metrics['model']['mae_hours']:.1f} h")
overview, geography, model, quality = st.tabs(["Overview", "Geography", "Prediction quality", "Data & method"])


def chart(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", margin=dict(t=35, b=20))
    st.plotly_chart(fig, width="stretch")


with overview:
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Requests over time")
        chart(px.line(pd.DataFrame(load("monthly")), x="month", y="requests", markers=True, color_discrete_sequence=["#4dd6b4"]))
    with right:
        st.subheader("Most common complaints")
        chart(px.bar(pd.DataFrame(load("complaints")).head(10).sort_values("requests"), x="requests", y="complaint_type", orientation="h", color_discrete_sequence=["#69a6ff"]))
    st.subheader("When requests arrive")
    chart(px.bar(pd.DataFrame(load("hourly")), x="hour", y="requests", color_discrete_sequence=["#4dd6b4"]))
with geography:
    st.subheader("Complaint hotspots")
    points = pd.DataFrame(load("hotspots"))
    if not points.empty:
        st.map(points.rename(columns={"latitude": "lat", "longitude": "lon"}), size="requests", zoom=9)
        st.caption("Bubble size represents request volume. At most 2,000 most active cells are shown; map tiles need internet access.")
    else:
        st.info("No valid NYC coordinates in this run.")
    chart(px.bar(pd.DataFrame(load("boroughs")), x="borough", y="requests", color_discrete_sequence=["#69a6ff"]))
with model:
    st.subheader("Predicting closure duration")
    comparison = pd.DataFrame([dict(model=name.title(), **metrics[name]) for name in ("model", "baseline")])
    st.dataframe(comparison, hide_index=True, width="stretch")
    improvement = metrics["baseline"]["mae_hours"] - metrics["model"]["mae_hours"]
    st.write(f"The model's MAE is {abs(improvement):.2f} hours {'lower' if improvement >= 0 else 'higher'} than the training-median baseline.")
    sample = pd.DataFrame(load("prediction_sample"))
    chart(px.scatter(sample, x="resolution_hours", y="predicted_hours", color="borough", opacity=0.5,
                     hover_data=["complaint_type"], labels={"resolution_hours": "Actual hours", "predicted_hours": "Predicted hours"}))
    st.caption("Deterministic sample of up to 1,000 test predictions. Metrics use the complete test set.")
    st.write(f"Training: {metrics['training_rows']:,} requests · Test: {metrics['test_rows']:,} requests")
    st.info(metrics["limitation"])
with quality:
    st.subheader("Reproducible method")
    st.write("CSV → explicit schema → deduplication & timestamp validation → partitioned Parquet → Spark SQL → MLlib random forest → dashboard")
    st.write("The model learns log(1 + closure hours). Features: complaint type, agency, borough, creation hour, weekday, and month. Category encoders are fitted only on training data and support unseen values.")
    st.write("Training requests must be created and closed before the cutoff. Test requests are created after the cutoff and closed by the snapshot. Open requests remain in volume charts but cannot supply a duration label.")
    st.write("Raw rows removed or outside snapshot:", summary["removed_or_outside_snapshot"])
    st.write("Requests without observed closure:", summary["without_observed_closure"])
    st.write("Invalid negative durations:", summary["negative_durations"])
    st.json(run)
    st.download_button("Download evaluation metrics", json.dumps(metrics, indent=2), "metrics.json", "application/json")
    st.caption("Source: https://data.cityofnewyork.us/resource/erm2-nwe9.json · Closure time is an administrative measure and does not prove the underlying problem was resolved.")

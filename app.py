import os
import plotly.express as px
import streamlit as st
from feedback import pipeline
from feedback.analysis import priorities, topics, trend, weekly
from feedback.report import build_pdf

st.set_page_config(page_title="Feedback Intelligence", layout="wide")
st.title("Feedback Intelligence System")
os.makedirs("data", exist_ok=True)

with st.sidebar:
    st.header("Fetch reviews")
    st.caption("Use a separate database (delete data/reviews.db) when you switch apps.")
    play_id = st.text_input("Play Store package", "com.spotify.music")
    ios_id = st.text_input("App Store numeric ID", "324684580")
    country = st.text_input("Country code", "in")
    csv = st.file_uploader("Survey CSV", type="csv")
    if st.button("Fetch and analyse"):
        with st.spinner("Working (the first run downloads the model)..."):
            _, errors = pipeline.run(play_id.strip(), ios_id.strip(), csv, country.strip())
        for e in errors:
            st.warning(e)

df = pipeline.load()
if df.empty:
    st.info("Fetch reviews from the sidebar to begin.")
    st.stop()

c1, c2, c3 = st.columns(3)
dates = c1.date_input("Date range", (df["date"].min().date(), df["date"].max().date()))
sources = c2.multiselect("Source", sorted(df["source"].unique()), sorted(df["source"].unique()))
moods = c3.multiselect("Sentiment", ["positive", "neutral", "negative"], ["positive", "neutral", "negative"])
if len(dates) != 2:
    st.stop()
base = df[df["source"].isin(sources) & df["date"].dt.date.between(*dates)]
view = base[base["sentiment"].isin(moods)]
if view.empty:
    st.warning("No reviews match these filters.")
    st.stop()

label, change = trend(base)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Reviews", len(view))
m2.metric("Average rating", f"{view['rating'].mean():.2f}" if view["rating"].notna().any() else "n/a")
m3.metric("Negative share", f"{base['sentiment'].eq('negative').mean():.0%}")
m4.metric("7-day trend", label, f"{change:+.2f}")
if (df["model"] == "vader").any():
    st.caption("Some reviews were scored with the VADER fallback.")

left, right = st.columns(2)
left.plotly_chart(px.line(weekly(base), x="week_ending", y="score", markers=True, title="Sentiment by week"))
right.plotly_chart(px.histogram(view, x="date", color="source", title="Review volume"))

st.subheader("Issue priority")
issues = priorities(base)
for r in issues[issues["critical"]].itertuples():
    st.error(f"Critical: {r.category} ({r.this_week} negative reviews in the latest week)")
st.dataframe(issues, hide_index=True)
st.subheader("Trending words in this week's complaints")
st.dataframe(topics(base), hide_index=True)
st.subheader("Reviews")
st.dataframe(view[["date", "source", "rating", "sentiment", "confidence", "category", "text"]]
             .sort_values("date", ascending=False), hide_index=True)
st.download_button("Download weekly PDF report", build_pdf(base), "weekly_report.pdf", "application/pdf")

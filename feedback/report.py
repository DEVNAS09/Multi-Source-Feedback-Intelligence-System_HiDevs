"""Weekly PDF report."""
from io import BytesIO
from xml.sax.saxutils import escape
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .analysis import priorities, trend, weekly

def _chart(x, y, title):
    fig, ax = plt.subplots(figsize=(6.5, 2.4))
    ax.plot(x, y, marker="o")
    ax.set_title(title)
    fig.autofmt_xdate()
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=450, height=175)

def build_pdf(df):
    if df.empty:
        raise ValueError("No reviews to report on")
    s = getSampleStyleSheet()
    safe = lambda t: escape(t.encode("latin-1", "ignore").decode("latin-1"))
    end = df["date"].max().normalize()
    week = df[df["date"].dt.normalize() > end - __import__("pandas").Timedelta(days=7)]
    w, (label, change) = weekly(df), trend(df)
    story = [
        Paragraph("Weekly Feedback Insight Report", s["Title"]),
        Paragraph(f"7 days ending {end:%d %b %Y}. Sources: {', '.join(sorted(week['source'].unique()))}.", s["Normal"]),
        Paragraph(f"Reviews: {len(week)}. Negative: {week['sentiment'].eq('negative').mean():.0%}. "
                  f"Trend against previous 4 weeks: {label} ({change:+.2f}).", s["Normal"]),
        Spacer(1, 12),
        _chart(w["week_ending"], w["score"], "Average sentiment (-1 to 1)"),
        _chart(w["week_ending"], w["reviews"], "Review volume"),
        Paragraph("Top issues", s["Heading2"]),
    ]
    top = priorities(df).query("this_week > 0").head(5)
    if top.empty:
        story.append(Paragraph("No negative reviews this week.", s["Normal"]))
    else:
        data = [["Issue", "This week", "Growth", "Priority", "Critical"]] + [
            [r.category, r.this_week, f"{r.growth:+.0%}", r.priority, "YES" if r.critical else "-"]
            for r in top.itertuples()]
        story.append(Table(data, style=TableStyle([
            ("GRID", (0, 0), (-1, -1), .5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)])))
        story += [Paragraph(f"<b>{escape(r.category)}:</b> {safe(r.example)}", s["Normal"]) for r in top.itertuples()]
    out = BytesIO()
    SimpleDocTemplate(out, title="Weekly Feedback Report").build(story)
    return out.getvalue()

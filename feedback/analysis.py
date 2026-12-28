"""Sentiment, categories, trends and issue priority."""
import logging, re
from collections import Counter
from functools import lru_cache
import pandas as pd

log = logging.getLogger(__name__)
MODEL = "cardiffnlp/twitter-roberta-base-sentiment-latest"
CATEGORIES = {
    "Crash / bug": r"crash|bug|freez|hang|not work|not open|error|glitch",
    "Login / account": r"log ?in|sign ?in|otp|password|account",
    "Payment / billing": r"pay|refund|charg|money|subscription|transaction",
    "Performance": r"slow|lag|loading|battery|heat",
    "Feature request": r"please add|wish|would be|feature|option to|need an?\b",
    "Support": r"support|customer care|service|response",
}
STOP = set("the and for app this that with not but you are was have has very its it's from "
           "they will can all just too when after been please can't don't".split())

@lru_cache(maxsize=1)
def _model():
    try:
        from transformers import pipeline
        return "roberta", pipeline("sentiment-analysis", model=MODEL)
    except Exception as e:
        log.warning("Transformer unavailable, using VADER: %s", e)
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        return "vader", SentimentIntensityAnalyzer()

def categorize(text):
    t = text.lower()
    return next((name for name, pat in CATEGORIES.items() if re.search(r"\b(?:" + pat + ")", t)), "Other")

def analyze(df):
    df = df.copy()
    if df.empty:
        return df
    name, model = _model()
    if name == "roberta":
        out = model(df["text"].tolist(), truncation=True, max_length=512, batch_size=16)
        df["sentiment"] = [o["label"].lower() for o in out]
        df["confidence"] = [o["score"] for o in out]
    else:  # VADER confidence is a proxy from the compound score, not a probability
        c = [model.polarity_scores(t)["compound"] for t in df["text"]]
        df["sentiment"] = ["positive" if x >= .05 else "negative" if x <= -.05 else "neutral" for x in c]
        df["confidence"] = [abs(x) if abs(x) >= .05 else 1 - abs(x) for x in c]
    sign = df["sentiment"].map({"positive": 1, "neutral": 0, "negative": -1})
    df["score"] = sign * df["confidence"]
    df["category"] = df["text"].map(categorize)
    df["model"] = name
    return df

def _weeks_ago(df):
    """0 = the 7 days ending at the newest review."""
    return (df["date"].max().normalize() - df["date"].dt.normalize()).dt.days // 7

def weekly(df):
    d = df.assign(w=_weeks_ago(df), neg=df["sentiment"].eq("negative"))
    g = d.groupby("w").agg(reviews=("score", "size"), score=("score", "mean"), negative_share=("neg", "mean"))
    end = df["date"].max().normalize()
    g["week_ending"] = [end - pd.Timedelta(weeks=int(w)) for w in g.index]
    return g.sort_values("week_ending")

def trend(df):
    w = _weeks_ago(df)
    now, before = df[w == 0]["score"], df[w.between(1, 4)]["score"]
    if len(now) < 5 or len(before) < 5:
        return "Not enough data", 0.0
    change = now.mean() - before.mean()
    return ("Improving" if change > .05 else "Declining" if change < -.05 else "Stable"), float(change)

def priorities(df):
    w = _weeks_ago(df)
    neg = df[df["sentiment"] == "negative"]
    recent_total = int((w[neg.index] == 0).sum())
    rows = []
    for cat, g in neg.groupby("category"):
        gw = w[g.index]
        recent, base = int((gw == 0).sum()), gw.between(1, 4).sum() / 4
        growth = (recent - base) / base if base else 0.0
        rows.append({"category": cat, "negative": len(g), "this_week": recent,
                     "growth": round(float(growth), 2),
                     "priority": round(float(recent * g["confidence"].mean() * (1 + max(growth, 0))), 1),
                     "critical": bool(cat != "Other" and recent >= 5 and recent >= .2 * recent_total),
                     "example": g.sort_values("date", ascending=False)["text"].iloc[0][:200]})
    cols = ["category", "negative", "this_week", "growth", "priority", "critical", "example"]
    return pd.DataFrame(rows, columns=cols).sort_values(["priority", "negative"], ascending=False)

def topics(df, n=10):
    recent = df[(_weeks_ago(df) == 0) & (df["sentiment"] == "negative")]
    words = Counter()
    for t in recent["text"]:
        words.update({x for x in re.findall(r"[a-z']{3,}", t.lower()) if x not in STOP})
    return pd.DataFrame(words.most_common(n), columns=["topic", "reviews"])

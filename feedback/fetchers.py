"""Fetch reviews into one schema: id, source, date, rating, text."""
import logging, time
import pandas as pd
import requests

log = logging.getLogger(__name__)
COLS = ["id", "source", "date", "rating", "text"]

def _frame(rows):
    df = pd.DataFrame(rows, columns=COLS)
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce", format="mixed").dt.tz_localize(None)
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    df["text"] = df["text"].fillna("").astype(str).str.strip()
    return df[df["date"].notna() & (df["text"] != "")].drop_duplicates(["source", "id"])

def _retry(fn, attempts=3):
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:
            log.warning("Attempt %d failed: %s", i + 1, e)
            if i == attempts - 1:
                raise
            time.sleep(2 ** i)

def play_store(app_id, country="in", count=500):
    from google_play_scraper import Sort, reviews
    result, _ = _retry(lambda: reviews(app_id, lang="en", country=country, sort=Sort.NEWEST, count=count))
    return _frame([(r["reviewId"], "Play Store", r["at"], r["score"], r["content"]) for r in result])

def app_store(app_id, country="in", pages=10):
    rows = []
    for page in range(1, pages + 1):
        url = (f"https://itunes.apple.com/{country}/rss/customerreviews/page={page}/"
               f"id={app_id}/sortby=mostrecent/json")
        def get():
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            return r.json()
        try:
            entries = _retry(get).get("feed", {}).get("entry", [])
        except Exception:
            if rows:  # keep what we already have
                break
            raise
        if isinstance(entries, dict):
            entries = [entries]
        if not entries:
            break
        rows += [(e["id"]["label"], "App Store", e["updated"]["label"], e["im:rating"]["label"],
                  f'{e["title"]["label"]}. {e["content"]["label"]}')
                 for e in entries if "im:rating" in e]
    return _frame(rows)

def survey_csv(file):
    """CSV needs columns date and text; rating and id are optional."""
    df = pd.read_csv(file)
    df.columns = df.columns.str.strip().str.lower()
    missing = {"date", "text"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")
    if "id" not in df:
        df["id"] = pd.util.hash_pandas_object(df[["date", "text"]], index=False).astype(str)
    if "rating" not in df:
        df["rating"] = None
    df["id"] = df["id"].astype(str)
    df["source"] = "Survey"
    return _frame(df[COLS])

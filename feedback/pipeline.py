"""Fetch from every configured source, analyse, and cache in SQLite."""
import sqlite3
from contextlib import closing
import pandas as pd
from . import fetchers
from .analysis import analyze

DB = "data/reviews.db"

def load(db=DB):
    with closing(sqlite3.connect(db)) as con:
        try:
            return pd.read_sql("SELECT * FROM reviews", con, parse_dates=["date"])
        except pd.errors.DatabaseError:
            return pd.DataFrame()

def run(play_id=None, ios_id=None, csv=None, country="in", db=DB):
    jobs = [("Play Store", play_id, lambda: fetchers.play_store(play_id, country)),
            ("App Store", ios_id, lambda: fetchers.app_store(ios_id, country)),
            ("Survey", csv, lambda: fetchers.survey_csv(csv))]
    frames, errors = [], []
    for name, wanted, job in jobs:
        if not wanted:
            continue
        try:
            got = job()
            if got.empty:
                errors.append(f"{name}: no reviews returned")
            else:
                frames.append(got)
        except Exception as e:
            errors.append(f"{name}: {e}")
    old = load(db)
    if frames:
        new = analyze(pd.concat(frames, ignore_index=True))
        old = pd.concat([old, new], ignore_index=True).drop_duplicates(["source", "id"], keep="last")
        with closing(sqlite3.connect(db)) as con:
            old.to_sql("reviews", con, if_exists="replace", index=False)
    return old, errors

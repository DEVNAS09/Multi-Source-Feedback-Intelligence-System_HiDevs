"""Scheduled run: python weekly_report.py --play com.spotify.music --ios 324684580"""
import argparse, os
from feedback import pipeline
from feedback.report import build_pdf

p = argparse.ArgumentParser()
p.add_argument("--play"); p.add_argument("--ios"); p.add_argument("--csv"); p.add_argument("--country", default="in")
a = p.parse_args()
os.makedirs("data", exist_ok=True)
df, errors = pipeline.run(a.play, a.ios, a.csv, a.country)
for e in errors:
    print("Warning:", e)
with open("data/weekly_report.pdf", "wb") as f:
    f.write(build_pdf(df))
print("Saved data/weekly_report.pdf")

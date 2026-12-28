import io
import pandas as pd
import pytest
from feedback.analysis import categorize, priorities
from feedback.fetchers import survey_csv

def test_categorize():
    assert categorize("App keeps crashing") == "Crash / bug"
    assert categorize("Lovely design") == "Other"

def test_csv_requires_columns():
    with pytest.raises(ValueError):
        survey_csv(io.StringIO("comment\nhi\n"))

def test_critical_issue():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-12-01"] * 6), "sentiment": "negative",
                       "confidence": .9, "category": "Crash / bug", "text": "crash"})
    assert priorities(df).iloc[0]["critical"]

# Feedback Intelligence System
Collects Play Store, App Store and survey feedback, scores sentiment, ranks issues and produces a weekly PDF.

## Setup (Python 3.9+)
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    streamlit run app.py
    python -m pytest

No API keys are needed. The first analysis downloads the sentiment model.
Try the upload with `data/sample_survey.csv` (columns: date, text; optional rating, id).

## Weekly automation
Run `python weekly_report.py --play <package> --ios <id>` from cron or Task Scheduler.

## How it works
- `feedback/fetchers.py`: sources, retries, deduplication
- `feedback/analysis.py`: RoBERTa sentiment (VADER fallback), keyword categories, trends, priority
- `feedback/report.py`: PDF with charts and top issues
- `feedback/pipeline.py`: orchestration and SQLite cache
- Priority = this week's negatives x mean confidence x (1 + growth). Critical = at least 5 and 20% of the week's negatives.

## Limitations
- Play Store data comes from an unofficial scraper; Apple's RSS feed is limited and can return nothing.
- Categories are English keyword rules.
- The PDF drops characters outside Latin-1 (such as emoji).
- Sentiment accuracy has not been measured; hand-label about 150 reviews to measure it.

# NBA Game Predictor

Machine learning system for predicting NBA game totals (over/under). Collects data daily, trains on completed games, and improves predictions over time.

## How It Works

```
NBA API (schedule, team stats, injuries)
        │
        ▼
  Data Collection             ← daily automated collection
        │
        ▼
  Feature Engineering         ← ~50-100 features per game
  (pace, ratings, injuries,
   home/away splits, last 5/10)
        │
        ▼
  XGBoost Model               ← predicts total points (over/under line)
        │
        ▼
  Prediction + Confidence     ← stored with betting line odds
        │
        ▼
  Results Update              ← actual scores fetched after game
        │
        ▼
  Self-learning               ← model retrains on new completed games
        │
        ▼
  Backtesting & Tracking      ← performance metrics over time
```

## Features

- **Automated daily collection** — schedule, team stats, player injuries fetched automatically
- **Rich feature set** — offensive/defensive ratings, pace, home/away splits, last 5 and 10 game trends
- **XGBoost model** — gradient boosting with ~50-100 engineered features
- **Self-learning** — retrains automatically as new game results come in
- **Betting line integration** — collects over/under lines and odds for comparison
- **Backtesting** — full historical performance tracking
- **Docker** — fully containerized, deployed on Raspberry Pi 5

## Tech Stack

| Layer | Technology |
|---|---|
| ML model | XGBoost |
| Data source | NBA API, ESPN (injury data) |
| Feature engineering | pandas, scikit-learn |
| Database | PostgreSQL |
| API | FastAPI |
| Scheduling | APScheduler |
| Infrastructure | Docker Compose, Raspberry Pi 5 |

## Project Structure

```
src/
├── data_collection/
│   ├── collector.py         # Main data collection orchestrator
│   ├── nba_api_client.py    # NBA API integration
│   └── odds_client.py       # Betting odds collection
├── feature_engineering/     # Feature extraction and transformation
├── prediction/              # XGBoost model, inference
├── backtesting/             # Historical performance analysis
├── results_fetcher/         # Fetch actual game scores (ESPN)
├── api/                     # FastAPI endpoints
├── database.py              # PostgreSQL connection
├── db_models.py             # SQLAlchemy models
└── scheduler.py             # APScheduler daily jobs
```

## Running

```bash
docker compose up -d
```

Scheduler runs daily collection and model retraining automatically.

# Data Collection Module

Moduł do zbierania danych NBA z API i zapisywania do PostgreSQL.

## 📁 Pliki

- `nba_api_client.py` - Klient API do http://localhost:8000
- `collector.py` - Główny skrypt zbierający dane
- `scheduler.py` - APScheduler do automatyzacji (TODO)

## 🚀 Użycie

### 1. Test API Client

```python
from src.data_collection.nba_api_client import NBAApiClient

client = NBAApiClient()

# Health check
print(client.health_check())

# Today's schedule
schedule = client.get_schedule(day_offset=0)
print(f"Games today: {len(schedule)}")

# All team stats
stats = client.get_team_stats()
print(f"Teams: {len(stats)}")

# Injuries
injuries = client.get_injuries()
print(f"Injuries: {len(injuries)}")
```

### 2. Collect Data

```python
from src.data_collection.collector import DataCollector

collector = DataCollector()

# Collect today's games with full stats
games = collector.collect_games_with_stats(day_offset=0)
print(f"Collected {len(games)} games")
```

### 3. Run Full Collection

```bash
# Z poziomu projektu
python -m src.data_collection.collector
```

## 🗄️ Co jest zbierane?

### Schedule
- `game_id`, `game_date`, `home_team`, `away_team`
- `game_status`, `game_time_poland`

### Team Stats (dla każdej drużyny)
- **Basic:** pace, off_rating, def_rating, efg_pct, ts_pct, tov_pct
- **Home/Away splits:** pace_home, pace_away, off_rating_home, etc.
- **Last 5/10 games:** pace_last5, off_rating_last5, etc.
- **Full JSON:** Wszystkie dane z API

### Injuries
- `player_name`, `team_name`, `position`, `status`, `injury`
- **Impact metrics:** minutes_per_game, net_rating, usage_rate

### Games (połączone dane)
- Schedule info + team stats snapshot + injuries count
- Gotowe do feature engineering!

## 📊 Database Tables

- `schedule` - Harmonogram meczów
- `team_stats` - Snapshoty statystyk drużyn (daily)
- `injuries` - Kontuzje (daily snapshot)
- `games` - Kompletne dane meczów (stats + context)

## ⏰ Automatyzacja (TODO)

Zaplanowane zadania cron:
- **08:00** - Collect today's schedule + stats
- **12:00** - Generate predictions (Phase 4)
- **02:00** - Fetch yesterday's results (Phase 1.3)

## 🐛 Troubleshooting

### "Connection refused" error
- Sprawdź czy API działa: `curl http://localhost:8000`
- Sprawdź `.env`: `NBA_API_URL`

### "Database error"
- Sprawdź czy PostgreSQL działa: `docker compose ps`
- Sprawdź credentials w `.env`
- Zainicjalizuj DB: `python -m src.database` (TODO: add init script)

### "No data collected"
- Sprawdź czy są mecze dziś: `day_offset=0`
- Sprawdź logi: `logs/collector_*.log`

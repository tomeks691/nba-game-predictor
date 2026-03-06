"""SQLAlchemy models for NBA ML database."""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, Text, JSON, ForeignKey
)
from sqlalchemy.sql import func
from src.database import Base


class Game(Base):
    """Game data with team stats snapshot."""
    __tablename__ = "games"

    game_id = Column(String, primary_key=True)
    game_date = Column(Date, nullable=False, index=True)
    home_team = Column(String, nullable=False)
    away_team = Column(String, nullable=False)

    # Basic stats
    home_pace = Column(Float)
    away_pace = Column(Float)
    home_off_rating = Column(Float)
    away_off_rating = Column(Float)
    home_def_rating = Column(Float)
    away_def_rating = Column(Float)

    # Advanced stats
    home_efg_pct = Column(Float)
    away_efg_pct = Column(Float)
    home_ts_pct = Column(Float)
    away_ts_pct = Column(Float)
    home_tov_pct = Column(Float)
    away_tov_pct = Column(Float)

    # Home/Away splits
    home_pace_home = Column(Float)
    home_pace_away = Column(Float)
    away_pace_home = Column(Float)
    away_pace_away = Column(Float)
    home_off_rating_home = Column(Float)
    home_off_rating_away = Column(Float)
    away_off_rating_home = Column(Float)
    away_off_rating_away = Column(Float)

    # Last 5/10 games
    home_pace_last5 = Column(Float)
    home_pace_last10 = Column(Float)
    away_pace_last5 = Column(Float)
    away_pace_last10 = Column(Float)
    home_off_rating_last5 = Column(Float)
    home_off_rating_last10 = Column(Float)
    away_off_rating_last5 = Column(Float)
    away_off_rating_last10 = Column(Float)

    # Complete stats as JSON (all data from API)
    home_stats_json = Column(JSON)
    away_stats_json = Column(JSON)

    # Matchup data as JSON
    home_matchup_json = Column(JSON)
    away_matchup_json = Column(JSON)

    # Injuries count
    home_injuries_count = Column(Integer, default=0)
    away_injuries_count = Column(Integer, default=0)

    # Betting lines from odds provider (main line)
    betting_line_total = Column(Float)
    betting_over_odds = Column(Float)
    betting_under_odds = Column(Float)
    betting_line_spread = Column(Float)

    # Betting event ID
    odds_event_id = Column(String)

    # All available total lines (JSON)
    all_betting_lines = Column(JSON)

    # Context
    home_rest_days = Column(Integer)
    away_rest_days = Column(Integer)
    home_back_to_back = Column(Boolean, default=False)
    away_back_to_back = Column(Boolean, default=False)

    # Actual results (filled after game)
    actual_home_score = Column(Integer)
    actual_away_score = Column(Integer)
    actual_total = Column(Integer)
    actual_over = Column(Boolean)
    actual_under = Column(Boolean)

    # Meta
    collected_at = Column(DateTime(timezone=True), server_default=func.now())
    result_updated_at = Column(DateTime(timezone=True))

    def __repr__(self):
        return f"<Game {self.game_date}: {self.away_team} @ {self.home_team}>"


class TeamStats(Base):
    """Team statistics snapshot."""
    __tablename__ = "team_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    team_name = Column(String, nullable=False, index=True)
    snapshot_date = Column(Date, nullable=False, index=True)

    # Basic stats
    pace = Column(Float)
    off_rating = Column(Float)
    def_rating = Column(Float)
    efg_pct = Column(Float)
    ts_pct = Column(Float)
    oreb_pct = Column(Float)
    dreb_pct = Column(Float)
    tov_pct = Column(Float)
    fta_rate = Column(Float)

    # Home/Away
    pace_home = Column(Float)
    pace_away = Column(Float)
    off_rating_home = Column(Float)
    off_rating_away = Column(Float)
    def_rating_home = Column(Float)
    def_rating_away = Column(Float)

    # Last 5/10
    pace_last5 = Column(Float)
    pace_last10 = Column(Float)
    off_rating_last5 = Column(Float)
    off_rating_last10 = Column(Float)
    def_rating_last5 = Column(Float)
    def_rating_last10 = Column(Float)

    # Complete data as JSON
    full_stats_json = Column(JSON)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<TeamStats {self.team_name} on {self.snapshot_date}>"


class Injury(Base):
    """Player injury data."""
    __tablename__ = "injuries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    player_name = Column(String, nullable=False, index=True)
    team_name = Column(String, index=True)
    position = Column(String)
    status = Column(String)
    injury = Column(String)
    location = Column(String)
    detail = Column(String)
    abbreviation = Column(String)

    # Player impact metrics
    minutes_per_game = Column(Float)
    off_rating = Column(Float)
    def_rating = Column(Float)
    net_rating = Column(Float)
    usage_rate = Column(Float)

    snapshot_date = Column(Date, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<Injury {self.player_name} ({self.team_name}): {self.status}>"


class Prediction(Base):
    """ML predictions for games."""
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    game_id = Column(String, ForeignKey("games.game_id"), nullable=False, index=True)

    # Predictions
    predicted_total = Column(Float, nullable=False)
    predicted_home = Column(Float)
    predicted_away = Column(Float)
    prob_over = Column(Float, nullable=False)
    prob_under = Column(Float, nullable=False)
    confidence = Column(Float)

    # Recommendation
    recommendation = Column(String)  # 'OVER', 'UNDER', 'SKIP'
    bet_size = Column(Float)
    expected_value = Column(Float)

    # Model info
    model_version = Column(String, nullable=False)
    model_name = Column(String)

    # Evaluation (after game)
    was_correct = Column(Boolean)
    error_abs = Column(Float)
    error_pct = Column(Float)
    profit_loss = Column(Float)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    evaluated_at = Column(DateTime(timezone=True))

    def __repr__(self):
        return f"<Prediction {self.game_id}: {self.predicted_total} pts ({self.recommendation})>"


class Schedule(Base):
    """NBA game schedule."""
    __tablename__ = "schedule"

    game_id = Column(String, primary_key=True)
    game_date_est = Column(String, nullable=False, index=True)
    home_team = Column(String, nullable=False)
    away_team = Column(String, nullable=False)
    home_team_id = Column(Integer)
    away_team_id = Column(Integer)
    game_status = Column(String)
    game_time_poland = Column(String)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<Schedule {self.game_date_est}: {self.away_team} @ {self.home_team}>"

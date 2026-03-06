"""Data Collector - main script to collect NBA data and save to PostgreSQL."""

from datetime import datetime, date
from typing import List, Dict
from loguru import logger
import sys

from src.data_collection.nba_api_client import NBAApiClient
from src.data_collection.odds_client import OddsClient
from src.database import get_db
from src.db_models import Game, TeamStats, Injury, Schedule

# Setup logging
logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>")
logger.add("logs/collector_{time}.log", rotation="1 day", retention="30 days")


class DataCollector:
    """Collects NBA data from API and saves to database."""

    def __init__(self):
        self.client = NBAApiClient()
        self.odds_client = OddsClient()
        logger.info("DataCollector initialized")

    def collect_schedule(self, day_offset: int = 0) -> List[Schedule]:
        """Collect and save schedule data."""
        logger.info(f"Collecting schedule for day_offset={day_offset}")

        try:
            schedule_data = self.client.get_schedule(day_offset=day_offset)
            logger.info(f"Fetched {len(schedule_data)} games from API")

            saved_games = []
            with get_db() as db:
                for game_data in schedule_data:
                    # Check if already exists
                    existing = db.query(Schedule).filter(
                        Schedule.game_id == game_data['game_id']
                    ).first()

                    if existing:
                        logger.debug(f"Game {game_data['game_id']} already in DB, skipping")
                        continue

                    # Create new schedule entry
                    schedule = Schedule(
                        game_id=game_data['game_id'],
                        game_date_est=game_data['game_date_est'],
                        home_team=game_data['home_team'],
                        away_team=game_data['away_team'],
                        home_team_id=game_data.get('home_team_id'),
                        away_team_id=game_data.get('away_team_id'),
                        game_status=game_data.get('game_status'),
                        game_time_poland=game_data.get('game_time_poland')
                    )

                    db.add(schedule)
                    saved_games.append(schedule)
                    logger.debug(f"Added game: {game_data['away_team']} @ {game_data['home_team']}")

            logger.success(f"Saved {len(saved_games)} new games to schedule")
            return saved_games

        except Exception as e:
            logger.error(f"Error collecting schedule: {e}")
            raise

    def collect_team_stats(self) -> List[TeamStats]:
        """Collect and save all team statistics."""
        logger.info("Collecting team stats")

        try:
            stats_data = self.client.get_team_stats()
            logger.info(f"Fetched stats for {len(stats_data)} teams")

            today = date.today()
            saved_stats = []

            with get_db() as db:
                for team_data in stats_data:
                    # Check if we already have today's snapshot
                    existing = db.query(TeamStats).filter(
                        TeamStats.team_name == team_data['team_name'],
                        TeamStats.snapshot_date == today
                    ).first()

                    if existing:
                        logger.debug(f"Stats for {team_data['team_name']} today already exist, skipping")
                        continue

                    # Create team stats entry
                    team_stats = TeamStats(
                        team_name=team_data['team_name'],
                        snapshot_date=today,
                        pace=team_data.get('pace'),
                        off_rating=team_data.get('off_rating'),
                        def_rating=team_data.get('def_rating'),
                        efg_pct=team_data.get('efg_pct'),
                        ts_pct=team_data.get('ts_pct'),
                        oreb_pct=team_data.get('oreb_pct'),
                        dreb_pct=team_data.get('dreb_pct'),
                        tov_pct=team_data.get('tov_pct'),
                        fta_rate=team_data.get('fta_rate'),
                        # Home/Away
                        pace_home=team_data.get('pace_home'),
                        pace_away=team_data.get('pace_away'),
                        off_rating_home=team_data.get('off_rating_home'),
                        off_rating_away=team_data.get('off_rating_away'),
                        def_rating_home=team_data.get('def_rating_home'),
                        def_rating_away=team_data.get('def_rating_away'),
                        # Last 5/10
                        pace_last5=team_data.get('pace_last5'),
                        pace_last10=team_data.get('pace_last10'),
                        off_rating_last5=team_data.get('off_rating_last5'),
                        off_rating_last10=team_data.get('off_rating_last10'),
                        def_rating_last5=team_data.get('def_rating_last5'),
                        def_rating_last10=team_data.get('def_rating_last10'),
                        # Full JSON
                        full_stats_json=team_data
                    )

                    db.add(team_stats)
                    saved_stats.append(team_stats)
                    logger.debug(f"Added stats for {team_data['team_name']}")

            logger.success(f"Saved stats for {len(saved_stats)} teams")
            return saved_stats

        except Exception as e:
            logger.error(f"Error collecting team stats: {e}")
            raise

    def collect_odds(self) -> Dict[str, Dict]:
        """
        Collect betting platform betting odds for NBA games.

        Returns:
            Dict mapping team names to odds data: {
                'New York Knicks vs Orlando Magic': {
                    'event_id': 8772789,
                    'main_line': {...},
                    'all_lines': [...]
                }
            }
        """
        logger.info("Collecting betting odds")

        try:
            # Get NBA events from betting platform
            events = self.odds_client.get_nba_events()
            logger.info(f"Found {len(events)} events on betting platform")

            odds_map = {}

            for event in events:
                event_id = event.get('eventId')
                match_name = event.get('matchName', '')

                if not event_id:
                    continue

                # Get detailed odds
                logger.debug(f"Fetching odds for event {event_id}: {match_name}")
                event_data = self.odds_client.get_event_odds(event_id)

                if not event_data:
                    logger.warning(f"No data for event {event_id}")
                    continue

                # Extract total lines
                all_lines = self.odds_client.extract_total_lines(event_data)
                main_line = self.odds_client.extract_total_line(event_data)

                if main_line:
                    odds_map[match_name] = {
                        'event_id': event_id,
                        'match_name': match_name,
                        'main_line': main_line,
                        'all_lines': all_lines
                    }
                    logger.debug(f"Collected odds for {match_name}: {main_line['line']} ({main_line['over_odds']}/{main_line['under_odds']})")
                else:
                    logger.warning(f"No total line found for {match_name}")

                # Rate limiting - be nice to betting platform
                import time
                time.sleep(0.5)

            logger.success(f"Collected odds for {len(odds_map)} games")
            return odds_map

        except Exception as e:
            logger.error(f"Error collecting betting odds: {e}")
            import traceback
            traceback.print_exc()
            return {}

    def collect_injuries(self) -> List[Injury]:
        """Collect and save injury data."""
        logger.info("Collecting injuries")

        try:
            injuries_data = self.client.get_injuries()
            logger.info(f"Fetched {len(injuries_data)} injuries")

            today = date.today()
            saved_injuries = []

            with get_db() as db:
                # Delete old injuries for today (we'll refresh)
                db.query(Injury).filter(Injury.snapshot_date == today).delete()

                for injury_data in injuries_data:
                    injury = Injury(
                        player_name=injury_data['player_name'],
                        team_name=injury_data.get('team_name'),
                        position=injury_data.get('position'),
                        status=injury_data.get('status'),
                        injury=injury_data.get('injury'),
                        location=injury_data.get('location'),
                        detail=injury_data.get('detail'),
                        abbreviation=injury_data.get('abbreviation'),
                        minutes_per_game=injury_data.get('minutes_per_game'),
                        off_rating=injury_data.get('off_rating'),
                        def_rating=injury_data.get('def_rating'),
                        net_rating=injury_data.get('net_rating'),
                        usage_rate=injury_data.get('usage_rate'),
                        snapshot_date=today
                    )

                    db.add(injury)
                    saved_injuries.append(injury)
                    logger.debug(f"Added injury: {injury_data['player_name']} ({injury_data.get('team_name')})")

            logger.success(f"Saved {len(saved_injuries)} injuries")
            return saved_injuries

        except Exception as e:
            logger.error(f"Error collecting injuries: {e}")
            raise

    def collect_games_with_stats(self, day_offset: int = 0) -> List[Game]:
        """Collect games with full team stats and save to database."""
        logger.info(f"Collecting games with stats for day_offset={day_offset}")

        try:
            # First, collect schedule
            self.collect_schedule(day_offset=day_offset)

            # Collect team stats and injuries
            self.collect_team_stats()
            self.collect_injuries()

            # Collect betting odds
            betting_odds = self.collect_odds()

            # Now create Game entries with full data
            saved_games = []
            today = date.today()

            with get_db() as db:
                # Reload schedule games in this session
                # Note: API returns games with tomorrow's date (because games start late evening)
                # So we need to query for games from the API's perspective
                schedule_games = db.query(Schedule).all()

                if not schedule_games:
                    logger.warning("No games in schedule")
                    return []

                logger.info(f"Found {len(schedule_games)} games in schedule")

                for sched in schedule_games:
                    # Get team stats
                    home_stats = db.query(TeamStats).filter(
                        TeamStats.team_name == sched.home_team,
                        TeamStats.snapshot_date == today
                    ).first()

                    away_stats = db.query(TeamStats).filter(
                        TeamStats.team_name == sched.away_team,
                        TeamStats.snapshot_date == today
                    ).first()

                    if not home_stats or not away_stats:
                        logger.warning(f"Missing stats for game {sched.game_id}, skipping")
                        continue

                    # Get injuries count
                    home_injuries = db.query(Injury).filter(
                        Injury.team_name == sched.home_team,
                        Injury.snapshot_date == today
                    ).count()

                    away_injuries = db.query(Injury).filter(
                        Injury.team_name == sched.away_team,
                        Injury.snapshot_date == today
                    ).count()

                    # Check if game already exists
                    existing_game = db.query(Game).filter(Game.game_id == sched.game_id).first()
                    if existing_game:
                        logger.debug(f"Game {sched.game_id} already exists, skipping")
                        continue

                    # Match betting odds for this game
                    # Try to find matching game in betting odds
                    # betting platform format: "New York Knicks vs Orlando Magic" or "New York Knicks·Orlando Magic"
                    betting_line_total = None
                    betting_over_odds = None
                    betting_under_odds = None
                    odds_event_id = None
                    all_betting_lines = None

                    for match_name, odds_data in betting_odds.items():
                        # Match by checking if both team names appear in match_name
                        if sched.home_team in match_name and sched.away_team in match_name:
                            main_line = odds_data.get('main_line')
                            if main_line:
                                betting_line_total = main_line['line']
                                betting_over_odds = main_line['over_odds']
                                betting_under_odds = main_line['under_odds']
                                odds_event_id = str(odds_data['event_id'])
                                all_betting_lines = odds_data['all_lines']
                                logger.info(f"Matched betting odds for {sched.home_team} vs {sched.away_team}: {betting_line_total}")
                                break

                    if not betting_line_total:
                        logger.warning(f"No betting odds found for {sched.away_team} @ {sched.home_team}")

                    # Create game entry
                    # Parse date (handle both formats: "2025-12-07" and "2025-12-07T00:00:00Z")
                    game_date_str = sched.game_date_est.split('T')[0]  # Take only date part
                    game = Game(
                        game_id=sched.game_id,
                        game_date=datetime.strptime(game_date_str, "%Y-%m-%d").date(),
                        home_team=sched.home_team,
                        away_team=sched.away_team,
                        # Home stats
                        home_pace=home_stats.pace,
                        home_off_rating=home_stats.off_rating,
                        home_def_rating=home_stats.def_rating,
                        home_efg_pct=home_stats.efg_pct,
                        home_ts_pct=home_stats.ts_pct,
                        home_tov_pct=home_stats.tov_pct,
                        home_pace_home=home_stats.pace_home,
                        home_pace_away=home_stats.pace_away,
                        home_off_rating_home=home_stats.off_rating_home,
                        home_off_rating_away=home_stats.off_rating_away,
                        home_pace_last5=home_stats.pace_last5,
                        home_pace_last10=home_stats.pace_last10,
                        home_off_rating_last5=home_stats.off_rating_last5,
                        home_off_rating_last10=home_stats.off_rating_last10,
                        home_stats_json=home_stats.full_stats_json,
                        # Away stats
                        away_pace=away_stats.pace,
                        away_off_rating=away_stats.off_rating,
                        away_def_rating=away_stats.def_rating,
                        away_efg_pct=away_stats.efg_pct,
                        away_ts_pct=away_stats.ts_pct,
                        away_tov_pct=away_stats.tov_pct,
                        away_pace_home=away_stats.pace_home,
                        away_pace_away=away_stats.pace_away,
                        away_off_rating_home=away_stats.off_rating_home,
                        away_off_rating_away=away_stats.off_rating_away,
                        away_pace_last5=away_stats.pace_last5,
                        away_pace_last10=away_stats.pace_last10,
                        away_off_rating_last5=away_stats.off_rating_last5,
                        away_off_rating_last10=away_stats.off_rating_last10,
                        away_stats_json=away_stats.full_stats_json,
                        # Injuries
                        home_injuries_count=home_injuries,
                        away_injuries_count=away_injuries,
                        # Betting odds from betting platform
                        betting_line_total=betting_line_total,
                        betting_over_odds=betting_over_odds,
                        betting_under_odds=betting_under_odds,
                        odds_event_id=odds_event_id,
                        all_betting_lines=all_betting_lines
                    )

                    db.add(game)
                    saved_games.append(game)
                    logger.info(f"Created game: {game.away_team} @ {game.home_team}")

            logger.success(f"Saved {len(saved_games)} complete games")
            return saved_games

        except Exception as e:
            logger.error(f"Error collecting games with stats: {e}")
            raise

    def run_daily_collection(self):
        """Run complete daily data collection."""
        logger.info("=" * 80)
        logger.info("Starting daily data collection")
        logger.info("=" * 80)

        try:
            # Collect today's games
            games = self.collect_games_with_stats(day_offset=0)

            logger.info("=" * 80)
            logger.success(f"Daily collection completed! Collected {len(games)} games")
            logger.info("=" * 80)

            return games

        except Exception as e:
            logger.error(f"Daily collection failed: {e}")
            raise


def main():
    """Main entry point."""
    collector = DataCollector()
    collector.run_daily_collection()


if __name__ == "__main__":
    main()

"""Results Updater - updates database with actual game results."""

from datetime import datetime, date, timedelta
from typing import List
from loguru import logger

from src.results_fetcher.espn_client import ESPNClient
from src.database import get_db
from src.db_models import Game


class ResultsUpdater:
    """Updates games in database with actual results from ESPN."""

    def __init__(self):
        self.espn_client = ESPNClient()
        logger.info("ResultsUpdater initialized")

    def update_game_results(self, game_date: date) -> int:
        """
        Fetch results from ESPN and update games in database.

        Args:
            game_date: Date to fetch results for

        Returns:
            Number of games updated
        """
        logger.info(f"Updating results for {game_date}")

        try:
            # Get results from ESPN
            results = self.espn_client.get_games_results(game_date)
            logger.info(f"ESPN returned {len(results)} finished games")

            if not results:
                logger.warning(f"No finished games found for {game_date}")
                return 0

            updated_count = 0

            with get_db() as db:
                for result in results:
                    home_team = result['home_team']
                    away_team = result['away_team']

                    # Find matching game in our database
                    # Note: Team names might differ slightly between ESPN and NBA API
                    game = db.query(Game).filter(
                        Game.game_date == game_date,
                        Game.home_team.like(f"%{home_team.split()[-1]}%"),  # Match by last word (e.g., "Cavaliers")
                        Game.away_team.like(f"%{away_team.split()[-1]}%")
                    ).first()

                    if not game:
                        logger.warning(f"Game not found in DB: {away_team} @ {home_team}")
                        continue

                    # Update with actual results
                    game.actual_home_score = result['home_score']
                    game.actual_away_score = result['away_score']
                    game.actual_total = result['total']

                    # Calculate Over/Under based on betting line
                    if game.betting_line_total:
                        if result['total'] > game.betting_line_total:
                            game.actual_over = True
                            game.actual_under = False
                        elif result['total'] < game.betting_line_total:
                            game.actual_over = False
                            game.actual_under = True
                        else:
                            # Push (exactly on the line)
                            game.actual_over = None
                            game.actual_under = None

                    game.result_updated_at = datetime.now()

                    updated_count += 1
                    logger.info(
                        f"Updated: {game.away_team} @ {game.home_team} = {result['total']} pts "
                        f"(Line: {game.betting_line_total}, "
                        f"Result: {'OVER' if game.actual_over else 'UNDER' if game.actual_under else 'PUSH'})"
                    )

            logger.success(f"Updated {updated_count} games for {game_date}")
            return updated_count

        except Exception as e:
            logger.error(f"Error updating results for {game_date}: {e}")
            import traceback
            traceback.print_exc()
            return 0

    def update_recent_games(self, days_back: int = 3) -> int:
        """
        Update results for recent games.

        Args:
            days_back: Number of days back to check (default: 3)

        Returns:
            Total number of games updated
        """
        logger.info(f"Updating results for last {days_back} days")

        total_updated = 0
        today = date.today()

        for i in range(1, days_back + 1):
            game_date = today - timedelta(days=i)
            updated = self.update_game_results(game_date)
            total_updated += updated

        logger.success(f"Updated total of {total_updated} games")
        return total_updated

    def backfill_missing_results(self) -> int:
        """
        Find all games without results and try to fetch them.

        Returns:
            Number of games updated
        """
        logger.info("Backfilling missing results")

        with get_db() as db:
            # Find games without results
            games_without_results = db.query(Game).filter(
                Game.actual_total.is_(None)
            ).all()

            logger.info(f"Found {len(games_without_results)} games without results")

            if not games_without_results:
                return 0

        # Group by date
        dates_to_fetch = set()
        for game in games_without_results:
            dates_to_fetch.add(game.game_date)

        logger.info(f"Need to fetch results for {len(dates_to_fetch)} dates")

        total_updated = 0
        for game_date in sorted(dates_to_fetch):
            # Skip future dates
            if game_date >= date.today():
                continue

            updated = self.update_game_results(game_date)
            total_updated += updated

        logger.success(f"Backfilled {total_updated} games")
        return total_updated


def main():
    """Main entry point for results updater."""
    updater = ResultsUpdater()

    # Update yesterday's games (most common use case)
    yesterday = date.today() - timedelta(days=1)
    updater.update_game_results(yesterday)


if __name__ == "__main__":
    main()

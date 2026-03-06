"""Test script for results updater."""

import sys
sys.path.insert(0, '/Users/tomek/ml_basketball')

from datetime import date, timedelta
from src.results_fetcher.results_updater import ResultsUpdater
from src.database import get_db
from src.db_models import Game


def main():
    print("\n" + "=" * 80)
    print("Results Updater - Test Script")
    print("=" * 80 + "\n")

    updater = ResultsUpdater()

    # Test 1: Update yesterday's games (should have results)
    print("Test 1: Updating yesterday's results...")
    yesterday = date.today() - timedelta(days=1)
    updated = updater.update_game_results(yesterday)
    print(f"✅ Updated {updated} games from {yesterday}\n")

    # Test 2: Verify in database
    print("Test 2: Verifying results in database...")
    with get_db() as db:
        games_with_results = db.query(Game).filter(
            Game.actual_total.isnot(None)
        ).count()

        games_without_results = db.query(Game).filter(
            Game.actual_total.is_(None)
        ).count()

        print(f"  Games with results: {games_with_results}")
        print(f"  Games without results: {games_without_results}")

        # Show sample game with result
        sample = db.query(Game).filter(
            Game.actual_total.isnot(None)
        ).first()

        if sample:
            print(f"\nSample game with result:")
            print(f"  {sample.away_team} @ {sample.home_team}")
            print(f"  Date: {sample.game_date}")
            print(f"  Betting line: {sample.betting_line_total}")
            print(f"  Actual total: {sample.actual_total}")
            print(f"  Score: {sample.actual_away_score} - {sample.actual_home_score}")

            if sample.actual_over:
                result = "OVER ✅"
            elif sample.actual_under:
                result = "UNDER ✅"
            else:
                result = "PUSH"

            print(f"  Result: {result}")
            print()

    print("=" * 80)
    print("✅ Results Update Test Completed!")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()

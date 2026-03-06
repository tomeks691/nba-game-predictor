"""Test script for data collection."""

import sys
sys.path.insert(0, '/Users/tomek/ml_basketball')

from src.database import init_db, get_db
from src.data_collection.collector import DataCollector
from src.db_models import Game, TeamStats, Injury, Schedule

def main():
    print("\n" + "=" * 80)
    print("NBA ML Data Collection - Test Script")
    print("=" * 80 + "\n")

    # Step 1: Initialize database
    print("Step 1: Initializing database...")
    try:
        init_db()
        print("✅ Database initialized\n")
    except Exception as e:
        print(f"❌ Database initialization failed: {e}\n")
        return

    # Step 2: Test data collection
    print("Step 2: Testing data collection...")
    try:
        collector = DataCollector()
        games = collector.run_daily_collection()
        print(f"✅ Collected {len(games)} games\n")
    except Exception as e:
        print(f"❌ Data collection failed: {e}\n")
        import traceback
        traceback.print_exc()
        return

    # Step 3: Verify data in database
    print("Step 3: Verifying data in database...")
    try:
        with get_db() as db:
            schedule_count = db.query(Schedule).count()
            games_count = db.query(Game).count()
            teams_count = db.query(TeamStats).count()
            injuries_count = db.query(Injury).count()

            print(f"  Schedule entries: {schedule_count}")
            print(f"  Games: {games_count}")
            print(f"  Team stats snapshots: {teams_count}")
            print(f"  Injuries: {injuries_count}")
            print()

            # Show sample data
            if games_count > 0:
                print("Sample game:")
                game = db.query(Game).first()
                print(f"  {game.game_date}: {game.away_team} @ {game.home_team}")
                print(f"  Home pace: {game.home_pace}, Off rating: {game.home_off_rating}")
                print(f"  Away pace: {game.away_pace}, Off rating: {game.away_off_rating}")
                print(f"  Injuries: Home={game.home_injuries_count}, Away={game.away_injuries_count}")
                print()

            if injuries_count > 0:
                print("Sample injuries:")
                injuries = db.query(Injury).limit(5).all()
                for inj in injuries:
                    print(f"  - {inj.player_name} ({inj.team_name}): {inj.status}")
                print()

        print("✅ Data verification completed\n")

    except Exception as e:
        print(f"❌ Data verification failed: {e}\n")
        import traceback
        traceback.print_exc()
        return

    print("=" * 80)
    print("✅ ALL TESTS PASSED!")
    print("=" * 80 + "\n")

if __name__ == "__main__":
    main()

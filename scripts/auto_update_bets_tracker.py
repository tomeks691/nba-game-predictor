"""
Auto-update bets tracker with actual game results.

This script:
1. Connects to PostgreSQL (ml_basketball) - has actual game results
2. Connects to SQLite (bets_tracker) - has predictions
3. Matches predictions with actual results
4. Auto-updates 'hit' field (1 = correct, -1 = wrong, 0 = pending)
"""

import sqlite3
from datetime import datetime
from typing import Optional, Dict
from sqlalchemy import and_

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.database import get_db
from src.db_models import Game


class BetsTrackerUpdater:
    """Auto-updates bets tracker with actual results."""

    def __init__(
        self,
        bets_db_path: str = "/home/lucek/apps/bets_tracker/backend/bets.db"
    ):
        self.bets_db_path = bets_db_path

    def parse_date(self, date_str: str) -> Optional[str]:
        """Parse date string from MM/DD/YYYY to YYYY-MM-DD."""
        try:
            dt = datetime.strptime(date_str, "%m/%d/%Y")
            return dt.strftime("%Y-%m-%d")
        except:
            return None

    def check_prediction_correct(
        self,
        bet_recommendation: str,
        actual_total: int,
        betting_line: float
    ) -> Optional[bool]:
        """
        Check if prediction was correct.

        Args:
            bet_recommendation: e.g. "OVER 228.5" or "UNDER 220.5" or "NO BET"
            actual_total: actual game total points
            betting_line: betting line from game

        Returns:
            True if correct, False if wrong, None if can't determine
        """
        if bet_recommendation == "NO BET":
            return None  # Skip NO BET predictions

        parts = bet_recommendation.split()
        if len(parts) != 2:
            return None

        bet_type = parts[0]  # OVER or UNDER
        bet_line = float(parts[1])

        # Determine actual result
        if actual_total > betting_line:
            actual_result = "OVER"
        elif actual_total < betting_line:
            actual_result = "UNDER"
        else:
            return None  # Push (exactly on line)

        # Check if prediction was correct
        return (bet_type == actual_result)

    def find_matching_game(
        self,
        home_team: str,
        away_team: str,
        game_date: str,
        db_session
    ) -> Optional[Game]:
        """Find matching game in PostgreSQL database."""
        # Try exact match first
        game = db_session.query(Game).filter(
            and_(
                Game.game_date == game_date,
                Game.home_team == home_team,
                Game.away_team == away_team
            )
        ).first()

        if game:
            return game

        # Try fuzzy match (last word of team name)
        home_last = home_team.split()[-1]
        away_last = away_team.split()[-1]

        game = db_session.query(Game).filter(
            and_(
                Game.game_date == game_date,
                Game.home_team.like(f"%{home_last}%"),
                Game.away_team.like(f"%{away_last}%")
            )
        ).first()

        return game

    def update_predictions(self, dry_run: bool = False):
        """
        Update all predictions with actual results.

        Args:
            dry_run: If True, only show what would be updated without making changes
        """
        print("=" * 80)
        print("🔄 AUTO-UPDATE BETS TRACKER")
        print("=" * 80)

        if dry_run:
            print("⚠️  DRY RUN MODE - No changes will be made\n")

        # Connect to bets tracker SQLite
        bets_conn = sqlite3.connect(self.bets_db_path)
        bets_conn.row_factory = sqlite3.Row
        bets_cursor = bets_conn.cursor()

        # Get all predictions with hit=0 (not checked yet)
        bets_cursor.execute("""
            SELECT id, source_id, home_team, away_team, game_date,
                   bet_recommendation, hit
            FROM basketball_predictions
            WHERE hit = 0
            ORDER BY game_date DESC
        """)

        predictions = bets_cursor.fetchall()
        print(f"📊 Found {len(predictions)} unchecked predictions\n")

        if not predictions:
            print("✅ All predictions are already checked!")
            bets_conn.close()
            return

        # Process each prediction
        updated_count = 0
        correct_count = 0
        wrong_count = 0
        no_data_count = 0

        with get_db() as db:
            for pred in predictions:
                pred_id = pred['id']
                home_team = pred['home_team']
                away_team = pred['away_team']
                game_date_str = pred['game_date']
                bet_rec = pred['bet_recommendation']

                # Skip NO BET
                if bet_rec == "NO BET":
                    continue

                # Parse date
                game_date = self.parse_date(game_date_str)
                if not game_date:
                    print(f"⚠️  ID {pred_id}: Invalid date format '{game_date_str}'")
                    continue

                # Find matching game
                game = self.find_matching_game(home_team, away_team, game_date, db)

                if not game:
                    no_data_count += 1
                    continue

                # Check if we have actual result
                if game.actual_total is None:
                    no_data_count += 1
                    continue

                # Check if prediction was correct
                is_correct = self.check_prediction_correct(
                    bet_rec,
                    game.actual_total,
                    game.betting_line_total or 0
                )

                if is_correct is None:
                    continue  # Push or can't determine

                # Determine hit value
                # 1 = correct, -1 = wrong, 0 = pending
                hit_value = 1 if is_correct else -1

                # Update database
                if not dry_run:
                    bets_cursor.execute(
                        "UPDATE basketball_predictions SET hit = ? WHERE id = ?",
                        (hit_value, pred_id)
                    )

                # Display result
                status = "✅ WIN" if is_correct else "❌ LOSS"
                print(f"{status} | {game_date_str} | {away_team} @ {home_team}")
                print(f"     Bet: {bet_rec} | Actual: {game.actual_total} pts")

                updated_count += 1
                if is_correct:
                    correct_count += 1
                else:
                    wrong_count += 1

        # Commit changes
        if not dry_run:
            bets_conn.commit()

        bets_conn.close()

        # Summary
        print("\n" + "=" * 80)
        print("📊 SUMMARY")
        print("=" * 80)
        print(f"Total processed: {len(predictions)}")
        print(f"✅ Correct predictions: {correct_count}")
        print(f"❌ Wrong predictions: {wrong_count}")
        print(f"⏳ Waiting for results: {no_data_count}")
        print(f"🔄 Updated in database: {updated_count}")

        if updated_count > 0:
            accuracy = (correct_count / updated_count * 100)
            print(f"\n🎯 Accuracy: {accuracy:.2f}%")

        if dry_run:
            print("\n⚠️  DRY RUN - No changes were saved")
        else:
            print("\n✅ Database updated successfully!")

        print("=" * 80)


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description='Auto-update bets tracker with actual results')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be updated without making changes')

    args = parser.parse_args()

    updater = BetsTrackerUpdater()
    updater.update_predictions(dry_run=args.dry_run)


if __name__ == "__main__":
    main()

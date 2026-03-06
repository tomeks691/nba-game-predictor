"""
Validate predictions from Raspberry Pi API against actual game results.

This script:
1. Fetches predictions from http://localhost:8000/predictions
2. Matches them with actual results in PostgreSQL database
3. Calculates accuracy, win rate, ROI
4. Displays detailed results
"""

import requests
from datetime import datetime
from typing import List, Dict, Optional
from sqlalchemy import and_
from collections import defaultdict

from src.database import get_db
from src.db_models import Game


class PredictionValidator:
    """Validates predictions against actual game results."""

    def __init__(self, api_url: str = "http://localhost:8000"):
        self.api_url = api_url

    def fetch_predictions(self, limit: int = 500) -> List[Dict]:
        """Fetch predictions from Raspberry Pi API."""
        try:
            response = requests.get(
                f"{self.api_url}/predictions",
                params={"limit": limit},
                timeout=10
            )
            response.raise_for_status()
            predictions = response.json()
            print(f"✅ Fetched {len(predictions)} predictions from API")
            return predictions
        except Exception as e:
            print(f"❌ Error fetching predictions: {e}")
            return []

    def parse_date(self, date_str: str) -> Optional[str]:
        """Parse date string from API format (MM/DD/YYYY) to YYYY-MM-DD."""
        try:
            # API returns dates like "01/02/2026"
            dt = datetime.strptime(date_str, "%m/%d/%Y")
            return dt.strftime("%Y-%m-%d")
        except Exception as e:
            print(f"⚠️  Error parsing date '{date_str}': {e}")
            return None

    def find_matching_game(self, prediction: Dict, db_session) -> Optional[Game]:
        """Find matching game in database."""
        game_date = self.parse_date(prediction['game_date'])
        if not game_date:
            return None

        home_team = prediction['home_team']
        away_team = prediction['away_team']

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

    def validate_prediction(self, prediction: Dict, game: Game) -> Optional[Dict]:
        """
        Validate a single prediction against actual result.

        Returns:
            Dict with validation result or None if no result available
        """
        # Skip if no actual result
        if game.actual_total is None:
            return None

        bet_rec = prediction.get('bet_recommendation', 'NO BET')

        # Skip NO BET recommendations
        if bet_rec == 'NO BET':
            return None

        # Parse bet recommendation
        # Format: "OVER 228.5" or "UNDER 226.5"
        parts = bet_rec.split()
        if len(parts) != 2:
            return None

        bet_type = parts[0]  # OVER or UNDER
        bet_line = float(parts[1])

        # Determine actual result
        actual_result = None
        if game.actual_over:
            actual_result = "OVER"
        elif game.actual_under:
            actual_result = "UNDER"
        else:
            # Push (exactly on the line)
            actual_result = "PUSH"

        # Check if prediction was correct
        is_correct = (bet_type == actual_result)

        return {
            'prediction_id': prediction['id'],
            'game_date': prediction['game_date'],
            'matchup': f"{prediction['away_team']} @ {prediction['home_team']}",
            'bet_recommendation': bet_rec,
            'bet_type': bet_type,
            'bet_line': bet_line,
            'actual_total': game.actual_total,
            'actual_result': actual_result,
            'is_correct': is_correct,
            'is_push': (actual_result == "PUSH"),
            'betting_line_total': game.betting_line_total,
            'prob_over': prediction.get('prob_over'),
            'prob_under': prediction.get('prob_under'),
        }

    def run_validation(self) -> Dict:
        """
        Run full validation process.

        Returns:
            Dict with validation statistics
        """
        print("=" * 80)
        print("🔍 PREDICTION VALIDATION")
        print("=" * 80)

        # Fetch predictions from API
        predictions = self.fetch_predictions()

        if not predictions:
            print("❌ No predictions found")
            return {}

        # Validate against database
        results = []
        matched_count = 0
        with_results_count = 0

        with get_db() as db:
            for pred in predictions:
                game = self.find_matching_game(pred, db)

                if not game:
                    continue

                matched_count += 1

                validation = self.validate_prediction(pred, game)
                if validation:
                    results.append(validation)
                    with_results_count += 1

        print(f"\n📊 Matching Summary:")
        print(f"  Total predictions: {len(predictions)}")
        print(f"  Matched in DB: {matched_count}")
        print(f"  With actual results: {with_results_count}")

        if not results:
            print("\n⚠️  No predictions with actual results found")
            return {}

        # Calculate statistics
        stats = self.calculate_statistics(results)

        # Display results
        self.display_results(results, stats)

        return {
            'predictions': results,
            'stats': stats
        }

    def calculate_statistics(self, results: List[Dict]) -> Dict:
        """Calculate performance statistics."""
        total_bets = len(results)
        wins = sum(1 for r in results if r['is_correct'] and not r['is_push'])
        losses = sum(1 for r in results if not r['is_correct'] and not r['is_push'])
        pushes = sum(1 for r in results if r['is_push'])

        # Win rate (excluding pushes)
        valid_bets = wins + losses
        win_rate = (wins / valid_bets * 100) if valid_bets > 0 else 0

        # ROI calculation (assuming -110 odds, standard American odds)
        # Win: +0.91 units (bet 1 to win 0.91)
        # Loss: -1 unit
        # Push: 0 units
        units_won = wins * 0.91
        units_lost = losses * 1.0
        net_units = units_won - units_lost
        roi = (net_units / total_bets * 100) if total_bets > 0 else 0

        # Break down by bet type
        over_results = [r for r in results if r['bet_type'] == 'OVER']
        under_results = [r for r in results if r['bet_type'] == 'UNDER']

        return {
            'total_bets': total_bets,
            'wins': wins,
            'losses': losses,
            'pushes': pushes,
            'win_rate': win_rate,
            'net_units': net_units,
            'roi': roi,
            'over_bets': len(over_results),
            'over_wins': sum(1 for r in over_results if r['is_correct'] and not r['is_push']),
            'under_bets': len(under_results),
            'under_wins': sum(1 for r in under_results if r['is_correct'] and not r['is_push']),
        }

    def display_results(self, results: List[Dict], stats: Dict):
        """Display validation results."""
        print("\n" + "=" * 80)
        print("📈 PERFORMANCE STATISTICS")
        print("=" * 80)

        print(f"\n📊 Overall Performance:")
        print(f"  Total Bets: {stats['total_bets']}")
        print(f"  Wins: {stats['wins']} ✅")
        print(f"  Losses: {stats['losses']} ❌")
        print(f"  Pushes: {stats['pushes']} ↔️")
        print(f"  Win Rate: {stats['win_rate']:.2f}%")
        print(f"  Net Units: {stats['net_units']:+.2f}")
        print(f"  ROI: {stats['roi']:+.2f}%")

        print(f"\n📊 By Bet Type:")
        if stats['over_bets'] > 0:
            over_wr = (stats['over_wins'] / stats['over_bets'] * 100)
            print(f"  OVER: {stats['over_wins']}/{stats['over_bets']} ({over_wr:.1f}% win rate)")
        if stats['under_bets'] > 0:
            under_wr = (stats['under_wins'] / stats['under_bets'] * 100)
            print(f"  UNDER: {stats['under_wins']}/{stats['under_bets']} ({under_wr:.1f}% win rate)")

        # Show recent results
        print("\n" + "=" * 80)
        print("📋 RECENT PREDICTIONS (Last 10)")
        print("=" * 80)

        for result in results[-10:]:
            status = "✅ WIN" if result['is_correct'] else ("↔️ PUSH" if result['is_push'] else "❌ LOSS")
            print(f"\n{result['game_date']} - {result['matchup']}")
            print(f"  Bet: {result['bet_recommendation']}")
            print(f"  Actual: {result['actual_total']} pts → {result['actual_result']}")
            print(f"  Result: {status}")

        print("\n" + "=" * 80)


def main():
    """Main entry point."""
    validator = PredictionValidator()
    validator.run_validation()


if __name__ == "__main__":
    main()

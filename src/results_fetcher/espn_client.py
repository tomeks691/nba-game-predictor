"""ESPN API Client - fetches NBA game results."""

import requests
from typing import Dict, Optional, List
from datetime import datetime, date
from loguru import logger


class ESPNClient:
    """Client for ESPN NBA API to fetch game results."""

    BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })

    def _get(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """Make GET request to ESPN API."""
        url = f"{self.BASE_URL}{endpoint}"
        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Error fetching {url}: {e}")
            raise

    def get_scoreboard(self, game_date: Optional[date] = None) -> Dict:
        """
        Get scoreboard for a specific date.

        Args:
            game_date: Date to fetch scores (default: today)

        Returns:
            Dict with all games and their scores
        """
        if game_date is None:
            game_date = date.today()

        # Format: YYYYMMDD
        date_str = game_date.strftime("%Y%m%d")

        try:
            data = self._get("/scoreboard", params={"dates": date_str})
            return data
        except Exception as e:
            logger.error(f"Error getting scoreboard for {date_str}: {e}")
            return {}

    def extract_game_result(self, game_data: Dict) -> Optional[Dict]:
        """
        Extract scores from ESPN game data.

        Args:
            game_data: Single game dict from ESPN API

        Returns:
            Dict with scores: {
                'espn_id': '401704960',
                'status': 'STATUS_FINAL',
                'home_team': 'Cleveland Cavaliers',
                'away_team': 'Golden State Warriors',
                'home_score': 113,
                'away_score': 95,
                'total': 208
            }
        """
        try:
            competitions = game_data.get('competitions', [])
            if not competitions:
                return None

            competition = competitions[0]
            competitors = competition.get('competitors', [])

            if len(competitors) != 2:
                return None

            # ESPN API: competitors[0] is home, competitors[1] is away
            home_team = competitors[0]
            away_team = competitors[1]

            status = game_data.get('status', {}).get('type', {}).get('name')

            # Only process finished games
            if status not in ['STATUS_FINAL', 'STATUS_FINAL_OVERTIME']:
                return None

            result = {
                'espn_id': game_data.get('id'),
                'status': status,
                'home_team': home_team.get('team', {}).get('displayName'),
                'away_team': away_team.get('team', {}).get('displayName'),
                'home_score': int(home_team.get('score', 0)),
                'away_score': int(away_team.get('score', 0)),
            }

            result['total'] = result['home_score'] + result['away_score']

            return result

        except Exception as e:
            logger.error(f"Error extracting game result: {e}")
            return None

    def get_games_results(self, game_date: Optional[date] = None) -> List[Dict]:
        """
        Get all finished games for a date with scores.

        Args:
            game_date: Date to fetch (default: today)

        Returns:
            List of game results
        """
        scoreboard = self.get_scoreboard(game_date)
        events = scoreboard.get('events', [])

        results = []
        for event in events:
            result = self.extract_game_result(event)
            if result:
                results.append(result)

        logger.info(f"Found {len(results)} finished games for {game_date}")
        return results


def get_client() -> ESPNClient:
    """Get configured ESPN client."""
    return ESPNClient()


if __name__ == "__main__":
    # Quick test
    from datetime import timedelta

    print("Testing ESPN API Client...\n")

    client = get_client()

    # Test with yesterday (games should be finished)
    yesterday = date.today() - timedelta(days=1)
    print(f"Fetching results for {yesterday}...")

    results = client.get_games_results(yesterday)
    print(f"\nFound {len(results)} finished games:\n")

    for result in results:
        print(f"{result['away_team']} @ {result['home_team']}")
        print(f"  Score: {result['away_score']} - {result['home_score']}")
        print(f"  Total: {result['total']}")
        print(f"  Status: {result['status']}")
        print()

    print("ESPN API Client test completed!")

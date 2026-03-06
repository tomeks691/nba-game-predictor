"""NBA API Client - fetches data from http://localhost:8000"""

import requests
from typing import List, Dict, Optional
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()


class NBAApiClient:
    """Client for NBA Stats API."""

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or os.getenv("NBA_API_URL", "http://localhost:8000")

    def _get(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """Make GET request to API."""
        url = f"{self.base_url}{endpoint}"
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            raise

    def get_schedule(self, day_offset: int = 0) -> List[Dict]:
        """
        Get schedule for a specific day.

        Args:
            day_offset: Day offset from today (0=today, 1=tomorrow, -1=yesterday)

        Returns:
            List of game dicts
        """
        return self._get("/schedule", params={"day_offset": day_offset})

    def get_team_stats(self, team_name: Optional[str] = None) -> Dict | List[Dict]:
        """
        Get team statistics.

        Args:
            team_name: Specific team name (e.g., 'Boston Celtics'), or None for all teams

        Returns:
            Single team dict or list of all teams
        """
        if team_name:
            # URL encode team name
            encoded_name = requests.utils.quote(team_name)
            return self._get(f"/team_stats/{encoded_name}")
        else:
            return self._get("/team_stats")

    def get_team_matchups(self, team_name: Optional[str] = None) -> Dict | List[Dict]:
        """
        Get team matchup/style statistics.

        Args:
            team_name: Specific team name, or None for all teams

        Returns:
            Single team dict or list of all teams
        """
        if team_name:
            encoded_name = requests.utils.quote(team_name)
            return self._get(f"/team_matchups/{encoded_name}")
        else:
            return self._get("/team_matchups")

    def get_injuries(self, team_name: Optional[str] = None) -> List[Dict]:
        """
        Get injury data.

        Args:
            team_name: Specific team name, or None for all injuries

        Returns:
            List of injury dicts
        """
        if team_name:
            encoded_name = requests.utils.quote(team_name)
            return self._get(f"/injuries/{encoded_name}")
        else:
            return self._get("/injuries")

    def get_raw_data_dump(self) -> List[Dict]:
        """
        Get complete data dump (stats + injuries).

        Returns:
            List of dicts with team_stats and injuries
        """
        return self._get("/raw_data_dump")

    def get_aggregate_today(self) -> List[Dict]:
        """
        Get aggregated data for today's games (stats + injuries + schedule).

        Returns:
            List of dicts with complete game data
        """
        return self._get("/aggregate_today")

    def health_check(self) -> Dict:
        """Check if API is responding."""
        return self._get("/")


# Convenience function
def get_client() -> NBAApiClient:
    """Get configured NBA API client."""
    return NBAApiClient()


if __name__ == "__main__":
    # Quick test
    client = get_client()

    print("Testing NBA API Client...")
    print("\n1. Health check:")
    print(client.health_check())

    print("\n2. Today's schedule:")
    schedule = client.get_schedule(day_offset=0)
    print(f"Found {len(schedule)} games today")
    if schedule:
        print(f"First game: {schedule[0]}")

    print("\n3. All team stats:")
    stats = client.get_team_stats()
    print(f"Found stats for {len(stats)} teams")

    print("\n4. Injuries:")
    injuries = client.get_injuries()
    print(f"Found {len(injuries)} injuries")

    print("\nAPI Client test completed!")

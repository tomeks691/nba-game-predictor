"""Odds API Client - fetches betting odds from betting provider"""

import requests
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import time

class OddsClient:
    """Client for odds API."""

    BASE_URL = "https://api.odds-provider.com/v2"
    NBA_TOURNAMENT_ID = 164

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'accept': 'application/json, text/plain, */*',
            'accept-language': 'en-GB,en;q=0.9,pl-PL;q=0.8,pl;q=0.7',
            'origin': 'https://odds-provider',
            'referer': 'https://odds-provider/',
            'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        })

    def _get(self, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """Make GET request to Odds API."""
        url = f"{self.BASE_URL}{endpoint}"
        try:
            response = self.session.get(url, params=params, timeout=15)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response: {e.response.text[:500]}")
            raise

    def get_nba_events(self, start_date: Optional[datetime] = None) -> List[Dict]:
        """
        Get NBA events (games) from odds provider.

        Args:
            start_date: Start date for events (default: now)

        Returns:
            List of event dicts with betting info
        """
        if start_date is None:
            start_date = datetime.utcnow()

        # Format: "2025-12-07 14:58:00"
        date_str = start_date.strftime("%Y-%m-%d %H:%M:%S")

        try:
            data = self._get(
                "/events/by-date",
                params={
                    "tournamentIds": self.NBA_TOURNAMENT_ID,
                    "startDate": date_str
                }
            )

            # API może zwracać różne struktury
            if isinstance(data, dict):
                # Jeśli jest dict, sprawdź klucze
                if 'events' in data:
                    return data['events']
                elif 'data' in data:
                    return data['data']
                else:
                    # Może być error
                    print(f"Unexpected response structure: {list(data.keys())}")
                    return []
            elif isinstance(data, list):
                return data
            else:
                print(f"Unexpected response type: {type(data)}")
                return []

        except Exception as e:
            print(f"Error getting NBA events: {e}")
            return []

    def get_event_odds(self, event_id: int) -> Dict:
        """
        Get detailed odds for a specific event.

        Args:
            event_id: Odds event ID

        Returns:
            Dict with event details and all betting markets
        """
        try:
            response = self._get(f"/events/{event_id}")
            # API zwraca: {"error": false, "dataIn": {...}, "data": [event_data]}
            if isinstance(response, dict) and 'data' in response:
                data_array = response['data']
                if data_array and len(data_array) > 0:
                    return data_array[0]  # Pierwszy element to event
            return response
        except Exception as e:
            print(f"Error getting odds for event {event_id}: {e}")
            return {}

    def extract_total_lines(self, event_data: Dict) -> List[Dict]:
        """
        Extract ALL over/under (total points) lines from event data.

        Args:
            event_data: Full event data from get_event_odds()

        Returns:
            List of dicts with all available total lines: [{
                'line': 220.5,
                'over_odds': 1.90,
                'under_odds': 1.90
            }, ...]
        """
        try:
            odds = event_data.get('odds', [])
            totals = {}

            for odd in odds:
                market_name = odd.get('marketName', '')
                name = odd.get('name', '')

                # Szukamy "Liczba punktów (z dogrywką)"
                if 'liczba punktów' in market_name.lower():
                    # Name zawiera: "powyżej 215.5" lub "poniżej 215.5"
                    if 'powyżej' in name.lower():
                        parts = name.split()
                        for part in parts:
                            try:
                                line = float(part)
                                if line not in totals:
                                    totals[line] = {}
                                totals[line]['over'] = odd.get('price')
                                totals[line]['over_uuid'] = odd.get('uuid')
                                break
                            except ValueError:
                                continue

                    elif 'poniżej' in name.lower():
                        parts = name.split()
                        for part in parts:
                            try:
                                line = float(part)
                                if line not in totals:
                                    totals[line] = {}
                                totals[line]['under'] = odd.get('price')
                                totals[line]['under_uuid'] = odd.get('uuid')
                                break
                            except ValueError:
                                continue

            # Zwróć wszystkie kompletne linie (gdzie są i over i under)
            all_lines = []
            for line, data in sorted(totals.items()):
                if 'over' in data and 'under' in data:
                    all_lines.append({
                        'line': line,
                        'over_odds': data['over'],
                        'under_odds': data['under'],
                        'over_uuid': data.get('over_uuid'),
                        'under_uuid': data.get('under_uuid'),
                        'market_name': 'Liczba punktów (z dogrywką)'
                    })

            return all_lines

        except Exception as e:
            print(f"Error extracting total lines: {e}")
            import traceback
            traceback.print_exc()
            return []

    def extract_total_line(self, event_data: Dict) -> Optional[Dict]:
        """
        Extract main over/under line (backwards compatibility).

        Returns the line with odds closest to 1.90-1.90 (most balanced).
        For all lines use extract_total_lines().
        """
        all_lines = self.extract_total_lines(event_data)

        if not all_lines:
            return None

        # Znajdź linię z najbardziej zbilansowanymi kursami (najbliżej 1.90-1.90)
        best_line = None
        best_balance = float('inf')

        for line_data in all_lines:
            # Skip quarter/half totals (< 150)
            if line_data['line'] < 150:
                continue

            # Oblicz jak daleko od idealnego balansu (1.90, 1.90)
            over_diff = abs(line_data['over_odds'] - 1.90)
            under_diff = abs(line_data['under_odds'] - 1.90)
            balance = over_diff + under_diff

            if balance < best_balance:
                best_balance = balance
                best_line = line_data

        return best_line

    def get_nba_games_with_odds(self, date: Optional[datetime] = None) -> List[Dict]:
        """
        Get NBA games with total lines.

        Args:
            date: Date to fetch games (default: today)

        Returns:
            List of dicts with game info + odds: [{
                'event_id': 8772789,
                'home_team': 'New York Knicks',
                'away_team': 'Orlando Magic',
                'start_time': '2025-12-07T19:30:00',
                'total_line': 220.5,
                'over_odds': 1.90,
                'under_odds': 1.90
            }]
        """
        if date is None:
            date = datetime.utcnow()

        # Get events list
        events = self.get_nba_events(start_date=date)
        print(f"Found {len(events)} NBA events")

        games_with_odds = []

        for event in events:
            event_id = event.get('eventId') or event.get('id')
            if not event_id:
                continue

            # Get detailed odds
            print(f"Fetching odds for event {event_id}...")
            event_details = self.get_event_odds(event_id)

            if not event_details:
                continue

            # Extract total line
            total_info = self.extract_total_line(event_details)

            # Extract team names (może być w matchName lub jako oddzielne pola)
            match_name = event.get('matchName', '')
            teams = match_name.split(' - ') if ' - ' in match_name else []

            game_info = {
                'event_id': event_id,
                'home_team': teams[0] if len(teams) > 0 else event.get('homeTeam', {}).get('name'),
                'away_team': teams[1] if len(teams) > 1 else event.get('awayTeam', {}).get('name'),
                'start_time': event.get('matchDate') or event.get('startDate'),
                'tournament_id': event.get('tournamentId'),
                'match_name': match_name,
            }

            if total_info:
                game_info.update({
                    'total_line': total_info['line'],
                    'over_odds': total_info['over_odds'],
                    'under_odds': total_info['under_odds'],
                })

            games_with_odds.append(game_info)

            # Rate limiting - be nice to the API
            time.sleep(0.5)

        return games_with_odds


# Convenience function
def get_client() -> OddsClient:
    """Get configured odds client."""
    return OddsClient()


if __name__ == "__main__":
    # Quick test
    print("Testing Odds API Client...\n")

    client = get_client()

    print("1. Fetching NBA events...")
    events = client.get_nba_events()
    print(f"   Found {len(events)} events")

    if events:
        print(f"\n2. First event sample:")
        first_event = events[0]
        event_id = first_event.get('eventId') or first_event.get('id')
        match_name = first_event.get('matchName', 'Unknown')
        print(f"   Event ID: {event_id}")
        print(f"   Match: {match_name}")
        print(f"   Date: {first_event.get('matchDate')}")

        print(f"\n3. Fetching odds for event {event_id}...")
        odds_data = client.get_event_odds(event_id)
        print(f"   Markets available: {len(odds_data.get('markets', []))}")

        total_line = client.extract_total_line(odds_data)
        if total_line:
            print(f"   Total line: {total_line['line']}")
            print(f"   Over: {total_line['over_odds']}")
            print(f"   Under: {total_line['under_odds']}")

    print("\n4. Getting all games with odds...")
    games = client.get_nba_games_with_odds()
    print(f"   Total games with odds: {len(games)}")

    for game in games[:3]:  # Show first 3
        print(f"\n   {game['away_team']} @ {game['home_team']}")
        print(f"   Total: {game.get('total_line')} (O:{game.get('over_odds')}, U:{game.get('under_odds')})")

    print("\nOdds API Client test completed!")

import os
import tempfile
import unittest

from src.bot import (
    get_leaderboard_text,
    record_match_result,
    replace_scorecard_message,
    update_match_scorecard,
)
from src.game import MatchState
from src.teams import get_league_teams


class FakeTelegramClient:
    def __init__(self):
        self.calls = []
        self._next_id = 10

    def call(self, method, payload):
        self.calls.append((method, payload))
        if method == "sendMessage":
            self._next_id += 1
            return {"ok": True, "result": {"message_id": self._next_id}}
        return {"ok": True, "result": True}


class TestBotMessaging(unittest.TestCase):
    def test_replace_deletes_previous_and_sends_new(self):
        client = FakeTelegramClient()
        new_id = replace_scorecard_message(client, 999, 5, "<b>Score</b>")
        self.assertEqual(client.calls[0][0], "deleteMessage")
        self.assertEqual(client.calls[0][1]["message_id"], 5)
        self.assertEqual(client.calls[1][0], "sendMessage")
        self.assertEqual(new_id, 11)

    def test_update_edits_mid_over_and_replaces_on_over_complete(self):
        client = FakeTelegramClient()
        teams = get_league_teams("bbl")
        match = MatchState(
            chat_id=123,
            league="bbl",
            home_team="Sydney Sixers",
            away_team="Sydney Thunder",
            home_xi=[p["name"] for p in teams["Sydney Sixers"]],
            away_xi=[p["name"] for p in teams["Sydney Thunder"]],
            total_overs=20,
        )
        first_id = update_match_scorecard(client, match, over_completed=False)
        self.assertEqual(first_id, 11)
        self.assertEqual(client.calls[-1][0], "sendMessage")

        update_match_scorecard(client, match, over_completed=False)
        self.assertEqual(client.calls[-1][0], "editMessageText")

        new_id = update_match_scorecard(client, match, over_completed=True)
        self.assertEqual(client.calls[-2][0], "deleteMessage")
        self.assertEqual(client.calls[-1][0], "sendMessage")
        self.assertEqual(new_id, 12)

    def test_leaderboard_records_winner(self):
        teams = get_league_teams("ipl")
        match = MatchState(
            chat_id=777,
            league="ipl",
            home_team="CSK",
            away_team="MI",
            home_xi=[p["name"] for p in teams["CSK"]],
            away_xi=[p["name"] for p in teams["MI"]],
            total_overs=2,
        )
        match.finished = True
        match.winner = "CSK"
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test.sqlite3")
            record_match_result(match, db_path=db_path)
            text = get_leaderboard_text(777, db_path=db_path)
            self.assertIn("CSK", text)
            self.assertIn("1W / 0L / 0T", text)


if __name__ == "__main__":
    unittest.main()

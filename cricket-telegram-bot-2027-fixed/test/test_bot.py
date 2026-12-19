import unittest

from src.bot import replace_scorecard_message, update_match_scorecard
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


if __name__ == "__main__":
    unittest.main()

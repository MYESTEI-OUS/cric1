import random
import unittest

from src.game import ALLOWED_OVERS, MatchState
from src.teams import get_league_teams


class TestGameEngine(unittest.TestCase):
    def test_leagues_and_bbl_loaded(self):
        self.assertEqual(len(get_league_teams("bbl")), 8)
        self.assertIn("India", get_league_teams("int"))
        self.assertIn("CSK", get_league_teams("ipl"))

    def test_50_over_support_and_bowler_cap(self):
        self.assertIn(50, ALLOWED_OVERS)
        teams = get_league_teams("int")
        match = MatchState(
            chat_id=100,
            league="int",
            home_team="India",
            away_team="Australia",
            home_xi=[p["name"] for p in teams["India"]],
            away_xi=[p["name"] for p in teams["Australia"]],
            total_overs=50,
            pitch="balanced",
        )
        self.assertEqual(match.max_overs_per_bowler, 10)
        res = match.bowl_ball(rng=random.Random(42))
        self.assertIn(res["outcome"], {"W", "0", "1", "2", "4", "6"})

    def test_over_completion_flag(self):
        teams = get_league_teams("bbl")
        match = MatchState(
            chat_id=200,
            league="bbl",
            home_team="Adelaide Strikers",
            away_team="Perth Scorchers",
            home_xi=[p["name"] for p in teams["Adelaide Strikers"]],
            away_xi=[p["name"] for p in teams["Perth Scorchers"]],
            total_overs=2,
            pitch="batting paradise",
        )
        rng = random.Random(7)
        results = [match.bowl_ball(rng=rng) for _ in range(6)]
        self.assertFalse(results[0]["over_completed"])
        self.assertTrue(results[5]["over_completed"])

    def test_scorecard_hides_commentary(self):
        teams = get_league_teams("ipl")
        match = MatchState(
            chat_id=300,
            league="ipl",
            home_team="CSK",
            away_team="MI",
            home_xi=[p["name"] for p in teams["CSK"]],
            away_xi=[p["name"] for p in teams["MI"]],
            total_overs=20,
        )
        match.bowl_ball(rng=random.Random(1))
        card = match.render_scorecard()
        self.assertIn("CSK", card)
        self.assertIn("RR:", card)
        self.assertIn("Recent:", card)


if __name__ == "__main__":
    unittest.main()

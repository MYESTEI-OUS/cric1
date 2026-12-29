import json
import random
import sqlite3
import unittest

from src.accounts import AccountStore, BackupError, derive_secret
from src.economy import (
    DAILY_BASE, DAILY_STEP, DAY, HOURLY_COINS, PACKS, EconomyStore, card_pool, card_rarity, draw_card,
)
from src.stats import StatsStore


def make():
    database = sqlite3.connect(":memory:")
    StatsStore(database)
    accounts = AccountStore(database, derive_secret("t", "s"))
    return accounts, EconomyStore(database, accounts), database


T0 = 1_800_000_000 // DAY * DAY + 3600  # an arbitrary day, one hour after midnight UTC


class EconomyTests(unittest.TestCase):
    def setUp(self):
        random.seed(11)
        self.accounts, self.eco, self.db = make()
        self.accounts.ensure(1, "Asha")
        self.accounts.ensure(2, "Ben")

    def test_card_pool_has_every_tier_and_rarity_follows_rating(self):
        pool = card_pool()
        self.assertTrue(all(pool[r] for r in ("common", "rare", "epic", "legendary")))
        self.assertIn("Virat Kohli", pool["legendary"])
        self.assertGreater(len(pool["common"]), len(pool["rare"]))
        self.assertGreater(len(pool["rare"]), len(pool["legendary"]))
        self.assertEqual(card_rarity("Virat Kohli"), "legendary")

    def test_welcome_gives_a_twelve_card_squad_once(self):
        cards = self.eco.welcome(1)
        self.assertEqual(len(cards), 12)
        self.assertEqual(self.eco.squad_size(1), 12)
        self.assertIsNone(self.eco.welcome(1))
        self.assertEqual(self.eco.squad_size(1), 12)

    def test_login_streak_grows_resets_and_reports_time_left(self):
        self.assertEqual(self.eco.login(1, T0)["streak"], 1)
        self.assertFalse(self.eco.login(1, T0 + 100)["new_day"])
        self.assertEqual(self.eco.login(1, T0 + DAY)["streak"], 2)
        self.assertEqual(self.eco.login(1, T0 + 2 * DAY)["streak"], 3)
        left = self.eco.streak_reset_in(1, T0 + 2 * DAY)
        self.assertTrue(DAY < left <= 2 * DAY)
        result = self.eco.login(1, T0 + 5 * DAY)  # two missed days
        self.assertEqual((result["streak"], result["reset"]), (1, True))
        self.assertEqual(self.eco.row(1)["best_streak"], 3)

    def test_daily_reward_once_per_day_and_grows_with_the_streak(self):
        first = self.eco.claim_daily(1, T0)
        self.assertEqual((first["ok"], first["coins"], first["gems"]), (True, DAILY_BASE, 1))
        again = self.eco.claim_daily(1, T0 + 600)
        self.assertFalse(again["ok"])
        self.assertTrue(0 < again["wait"] <= DAY)
        second = self.eco.claim_daily(1, T0 + DAY)
        self.assertEqual(second["coins"], DAILY_BASE + DAILY_STEP)
        for day in range(2, 7):
            seventh = self.eco.claim_daily(1, T0 + day * DAY)
        self.assertEqual(seventh["streak"], 7)
        self.assertEqual(seventh["gems"], 11)
        self.assertEqual(self.eco.row(1)["coins"], 5000 + sum(DAILY_BASE + DAILY_STEP * k for k in range(7)))

    def test_hourly_claim_has_a_cooldown(self):
        self.assertTrue(self.eco.claim_hourly(1, T0)["ok"])
        blocked = self.eco.claim_hourly(1, T0 + 1800)
        self.assertEqual((blocked["ok"], blocked["wait"]), (False, 1800))
        self.assertTrue(self.eco.claim_hourly(1, T0 + 3600)["ok"])

    def test_lucky_pick_grants_only_the_chosen_card_and_has_a_cooldown(self):
        result = self.eco.gspin_pick(1, 2, T0)
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["cards"]), 3)
        self.assertEqual(self.eco.squad_size(1), 1)
        self.assertEqual(self.eco.squad(1)[0]["name"], result["cards"][1]["name"])
        self.assertFalse(self.eco.gspin_pick(1, 1, T0 + 10)["ok"])
        self.assertTrue(self.eco.gspin_pick(1, 1, T0 + DAY)["ok"])
        with self.assertRaises(ValueError):
            self.eco.gspin_pick(1, 4, T0 + 5 * DAY)

    def test_packs_charge_the_right_currency_and_never_go_negative(self):
        free = self.eco.open_pack(1, "free", T0)
        self.assertTrue(free["ok"])
        self.assertEqual(len(free["cards"]), PACKS["free"]["cards"])
        self.assertEqual(self.eco.open_pack(1, "free", T0 + 60)["reason"], "cooldown")
        coins_before = self.eco.row(1)["coins"]
        paid = self.eco.open_pack(1, "standard", T0)
        self.assertEqual(self.eco.row(1)["coins"], coins_before - 2000)
        self.assertEqual(len(paid["cards"]), 5)
        self.assertEqual(self.eco.open_pack(1, "premium", T0)["reason"], "funds")  # 0 gems
        self.assertEqual(self.eco.row(1)["gems"], 0)

    def test_premium_pack_always_contains_a_rare_or_better(self):
        with self.db:
            self.eco._apply(1, "test", gems=10_000)
        for _ in range(40):
            cards = self.eco.open_pack(1, "premium", T0)["cards"]
            self.assertTrue(any(card["rarity"] != "common" for card in cards))

    def test_duplicates_can_be_sold_once(self):
        with self.db:
            self.eco._grant(1, ["Virat Kohli", "Virat Kohli", "Virat Kohli"])
        sold = self.eco.sell_duplicates(1)
        self.assertEqual((sold["count"], sold["coins"]), (2, 12000))
        self.assertEqual(self.eco.squad(1)[0]["qty"], 1)
        self.assertFalse(self.eco.sell_duplicates(1)["ok"])

    def test_sending_coins_validates_and_is_atomic(self):
        self.eco.send_coins(1, 2, 1000)
        self.assertEqual((self.eco.row(1)["coins"], self.eco.row(2)["coins"]), (4000, 6000))
        for bad in (0, -5, 10**9):
            with self.assertRaises(ValueError):
                self.eco.send_coins(1, 2, bad)
        with self.assertRaises(ValueError):
            self.eco.send_coins(1, 1, 5)
        with self.assertRaises(ValueError):
            self.eco.send_coins(1, 99, 5)
        self.assertEqual((self.eco.row(1)["coins"], self.eco.row(2)["coins"]), (4000, 6000))

    def test_team_name_rules(self):
        self.assertEqual(self.eco.set_team_name(1, "  phoniex   strikers "), "phoniex strikers")
        for bad in ("ab", "x" * 25, "<b>hi</b>"):
            with self.assertRaises(ValueError):
                self.eco.set_team_name(1, bad)

    def test_everything_survives_a_backup_and_an_old_backup_is_refused(self):
        self.eco.welcome(1)
        self.eco.claim_daily(1, T0)
        self.eco.set_team_name(1, "Gold XI")
        backup = self.accounts.export_backup(1)
        before = (self.eco.row(1), self.eco.squad(1))

        fresh_accounts, fresh_eco, _ = make()
        fresh_accounts.ensure(1, "Asha")
        fresh_accounts.import_backup(backup, 1)
        self.assertEqual((fresh_eco.row(1)["team_name"], fresh_eco.row(1)["gems"], fresh_eco.row(1)["streak"]),
                         (before[0]["team_name"], before[0]["gems"], before[0]["streak"]))
        self.assertEqual(fresh_eco.squad(1), before[1])

        self.eco.claim_hourly(1, T0)  # progress after the backup was made
        with self.assertRaisesRegex(BackupError, "older"):
            self.accounts.import_backup(backup, 1)

    def test_a_v3_database_is_migrated_without_losing_coins(self):
        database = sqlite3.connect(":memory:")
        database.execute(
            "CREATE TABLE players (user_id INTEGER PRIMARY KEY, player_id TEXT UNIQUE NOT NULL, name TEXT, "
            "coins INTEGER NOT NULL DEFAULT 5000 CHECK (coins >= 0), revision INTEGER NOT NULL DEFAULT 1, "
            "created_at INTEGER NOT NULL, last_daily INTEGER NOT NULL DEFAULT 0)"
        )
        database.execute("INSERT INTO players VALUES (7, 'SIM-000007', 'Old', 1234, 3, 1, 0)")
        database.commit()
        StatsStore(database)
        accounts = AccountStore(database, derive_secret("t", "s"))
        eco = EconomyStore(database, accounts)
        self.assertEqual(eco.row(7)["coins"], 1234)
        self.assertEqual(eco.row(7)["gems"], 0)

    def test_draw_card_respects_the_minimum_tier(self):
        for _ in range(100):
            self.assertNotEqual(card_rarity(draw_card((100, 0, 0, 0), minimum="epic")), "common")


if __name__ == "__main__":
    unittest.main()

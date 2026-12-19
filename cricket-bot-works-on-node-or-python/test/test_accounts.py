import json
import sqlite3
import unittest

from src.accounts import DAILY_COINS, DAILY_COOLDOWN, STARTING_COINS, AccountStore, BackupError, derive_secret
from src.stats import StatsStore


def make_store(secret="s1"):
    database = sqlite3.connect(":memory:")
    StatsStore(database)
    return AccountStore(database, derive_secret("token", secret)), database


class AccountTests(unittest.TestCase):
    def test_new_players_get_unique_ids_and_starter_coins(self):
        store, _ = make_store()
        first = store.ensure(1, "Asha")
        second = store.ensure(2, "Ben")
        self.assertEqual(first["player_id"], "SIM-000001")
        self.assertEqual(second["player_id"], "SIM-000002")
        self.assertEqual(first["coins"], STARTING_COINS)
        self.assertEqual(store.ensure(1, "Asha")["player_id"], "SIM-000001")

    def test_coins_never_go_negative(self):
        store, _ = make_store()
        store.ensure(1, "Asha")
        self.assertEqual(store.adjust_coins(1, -STARTING_COINS, "buy"), 0)
        with self.assertRaises(ValueError):
            store.adjust_coins(1, -1, "buy")
        self.assertEqual(store.get(1)["coins"], 0)

    def test_backup_round_trip_after_the_database_is_wiped(self):
        store, database = make_store()
        store.ensure(1, "Asha")
        store.adjust_coins(1, 150, "win")
        database.execute("INSERT INTO captain_stats (user_id, name, matches, wins) VALUES (1, 'Asha', 4, 3)")
        backup = store.export_backup(1)

        fresh, fresh_db = make_store()
        fresh.ensure(99, "Someone else")  # takes SIM-000001 in the new database
        restored = fresh.import_backup(backup, 1)
        self.assertEqual(restored["coins"], STARTING_COINS + 150)
        self.assertNotEqual(restored["player_id"], fresh.get(99)["player_id"])
        wins = fresh_db.execute("SELECT wins FROM captain_stats WHERE user_id = 1").fetchone()[0]
        self.assertEqual(wins, 3)

    def test_edited_backup_is_rejected(self):
        store, _ = make_store()
        store.ensure(1, "Asha")
        document = json.loads(store.export_backup(1))
        document["payload"]["account"]["coins"] = 10_000_000
        with self.assertRaisesRegex(BackupError, "signature"):
            store.import_backup(json.dumps(document).encode(), 1)

    def test_backup_from_another_bot_secret_is_rejected(self):
        store, _ = make_store("one")
        other, _ = make_store("two")
        store.ensure(1, "Asha")
        with self.assertRaisesRegex(BackupError, "signature"):
            other.import_backup(store.export_backup(1), 1)

    def test_backup_cannot_be_used_by_a_different_player(self):
        store, _ = make_store()
        store.ensure(1, "Asha")
        store.ensure(2, "Ben")
        with self.assertRaisesRegex(BackupError, "different player"):
            store.import_backup(store.export_backup(1), 2)

    def test_old_backup_cannot_restore_spent_coins(self):
        store, _ = make_store()
        store.ensure(1, "Asha")
        old = store.export_backup(1)
        store.adjust_coins(1, -4000, "buy card")
        with self.assertRaisesRegex(BackupError, "older"):
            store.import_backup(old, 1)
        self.assertEqual(store.get(1)["coins"], STARTING_COINS - 4000)

    def test_daily_reward_once_every_24_hours(self):
        store, _ = make_store()
        store.ensure(1, "Asha")
        first = store.claim_daily(1, now=1_000_000)
        self.assertTrue(first["claimed"])
        self.assertEqual(first["coins"], STARTING_COINS + DAILY_COINS)
        early = store.claim_daily(1, now=1_000_000 + DAILY_COOLDOWN - 60)
        self.assertFalse(early["claimed"])
        self.assertEqual(early["wait"], 60)
        self.assertEqual(store.get(1)["coins"], STARTING_COINS + DAILY_COINS)
        again = store.claim_daily(1, now=1_000_000 + DAILY_COOLDOWN)
        self.assertTrue(again["claimed"])
        self.assertEqual(again["coins"], STARTING_COINS + 2 * DAILY_COINS)
        with self.assertRaises(ValueError):
            store.claim_daily(99)

    def test_garbage_is_rejected(self):
        store, _ = make_store()
        for data in (b"not json", b"{}", b"[]", b"\xff\xfe"):
            with self.assertRaises(BackupError):
                store.import_backup(data, 1)


if __name__ == "__main__":
    unittest.main()

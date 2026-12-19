"""Player accounts: player IDs, coin balances and signed backup files.

Hosts with an ephemeral disk (such as Render's free plan) wipe the SQLite file on
every restart or deploy. `/store` therefore sends the player a backup file through
Telegram, and `/restore` loads it back.

Backups are signed with HMAC-SHA256 so a player cannot edit the file to forge coins.
They also carry a revision number, so an old backup cannot be replayed to get back
coins that were already spent.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import time

from .stats import CAPTAIN_COLUMNS

STARTING_COINS = 5000
DAILY_COINS = 500
DAILY_COOLDOWN = 24 * 60 * 60
BACKUP_FORMAT = "simulation-ai-backup"
BACKUP_VERSION = 1
MAX_BACKUP_BYTES = 200_000
SPECTATOR_COLUMNS = ("predictions", "correct", "points")


class BackupError(ValueError):
    """The backup file is unreadable, forged, for another player, or outdated."""


def derive_secret(token: str, override: str | None = None) -> bytes:
    """Signing key. Set BACKUP_SECRET so backups survive a bot-token change."""
    seed = override or f"simulation-ai-backup:{token}"
    return hashlib.sha256(seed.encode("utf-8")).digest()


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _whole_number(value, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BackupError(f"The backup has an invalid value for {field}.")
    return value


class AccountStore:
    def __init__(self, database: sqlite3.Connection, secret: bytes):
        self.database = database
        self.secret = secret
        with self.database:
            self.database.execute(
                "CREATE TABLE IF NOT EXISTS players ("
                "user_id INTEGER PRIMARY KEY, player_id TEXT UNIQUE NOT NULL, name TEXT, "
                f"coins INTEGER NOT NULL DEFAULT {STARTING_COINS} CHECK (coins >= 0), "
                "revision INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL, "
                "last_daily INTEGER NOT NULL DEFAULT 0)"
            )
            self.database.execute(
                "CREATE TABLE IF NOT EXISTS transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "user_id INTEGER NOT NULL, amount INTEGER NOT NULL, reason TEXT, created_at INTEGER NOT NULL)"
            )

    # ------------------------------------------------------------------ accounts
    def _next_player_id(self) -> str:
        row = self.database.execute(
            "SELECT COALESCE(MAX(CAST(SUBSTR(player_id, 5) AS INTEGER)), 0) + 1 FROM players"
        ).fetchone()
        return f"SIM-{row[0]:06d}"

    def get(self, user_id: int) -> dict | None:
        row = self.database.execute(
            "SELECT user_id, player_id, name, coins, revision, created_at, last_daily "
            "FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return None
        return dict(zip(
            ("user_id", "player_id", "name", "coins", "revision", "created_at", "last_daily"), row
        ))

    def ensure(self, user_id: int, name: str = "") -> dict:
        """Return the player's account, creating it (with starter coins) on first contact."""
        with self.database:
            account = self.get(user_id)
            if account is None:
                self.database.execute(
                    "INSERT INTO players (user_id, player_id, name, coins, created_at) VALUES (?, ?, ?, ?, ?)",
                    (user_id, self._next_player_id(), name, STARTING_COINS, int(time.time())),
                )
            elif name and name != account["name"]:
                self.database.execute("UPDATE players SET name = ? WHERE user_id = ?", (name, user_id))
        return self.get(user_id)

    def touch(self, user_id: int) -> None:
        """Mark the player's saved data as changed (invalidates older backups)."""
        with self.database:
            self.database.execute(
                "UPDATE players SET revision = revision + 1 WHERE user_id = ?", (user_id,)
            )

    def adjust_coins(self, user_id: int, delta: int, reason: str) -> int:
        """Add or remove coins atomically. Never lets a balance go below zero."""
        with self.database:
            cursor = self.database.execute(
                "UPDATE players SET coins = coins + ?, revision = revision + 1 "
                "WHERE user_id = ? AND coins + ? >= 0",
                (delta, user_id, delta),
            )
            if cursor.rowcount != 1:
                raise ValueError("Not enough coins.")
            self.database.execute(
                "INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                (user_id, delta, reason, int(time.time())),
            )
        return self.get(user_id)["coins"]

    def claim_daily(self, user_id: int, now: int | None = None) -> dict:
        """Give the daily coins once every 24 hours.

        Returns {"claimed": True, "amount", "coins"} or {"claimed": False, "wait", "coins"}.
        """
        now = int(time.time()) if now is None else int(now)
        account = self.get(user_id)
        if account is None:
            raise ValueError("There is no account yet.")
        wait = account["last_daily"] + DAILY_COOLDOWN - now
        if account["last_daily"] and wait > 0:
            return {"claimed": False, "wait": wait, "coins": account["coins"]}
        with self.database:
            self.database.execute(
                "UPDATE players SET coins = coins + ?, last_daily = ?, revision = revision + 1 "
                "WHERE user_id = ?",
                (DAILY_COINS, now, user_id),
            )
            self.database.execute(
                "INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                (user_id, DAILY_COINS, "daily reward", now),
            )
        return {"claimed": True, "amount": DAILY_COINS, "coins": self.get(user_id)["coins"]}

    # ------------------------------------------------------------------ backups
    def _row(self, table: str, user_id: int, columns: tuple[str, ...]) -> dict | None:
        row = self.database.execute(
            f"SELECT name, {', '.join(columns)} FROM {table} WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(zip(("name", *columns), row)) if row else None

    def export_backup(self, user_id: int) -> bytes:
        account = self.get(user_id)
        if account is None:
            raise BackupError("There is no account to back up yet.")
        payload = {
            "format": BACKUP_FORMAT,
            "version": BACKUP_VERSION,
            "user_id": user_id,
            "exported_at": int(time.time()),
            "account": {
                key: account[key] for key in ("player_id", "name", "coins", "revision", "created_at", "last_daily")
            },
            "captain_stats": self._row("captain_stats", user_id, CAPTAIN_COLUMNS),
            "spectator_stats": self._row("spectator_stats", user_id, SPECTATOR_COLUMNS),
        }
        signature = hmac.new(self.secret, _canonical(payload), hashlib.sha256).hexdigest()
        return json.dumps({"payload": payload, "signature": signature}, indent=1, ensure_ascii=False).encode("utf-8")

    def import_backup(self, data: bytes, user_id: int) -> dict:
        """Verify and load a backup for `user_id`. Returns the restored account."""
        if len(data) > MAX_BACKUP_BYTES:
            raise BackupError("That file is too large to be a backup.")
        try:
            document = json.loads(data.decode("utf-8"))
            payload = document["payload"]
            signature = document["signature"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
            raise BackupError("That file is not a valid backup.") from None
        if not isinstance(payload, dict) or not isinstance(signature, str):
            raise BackupError("That file is not a valid backup.")
        expected = hmac.new(self.secret, _canonical(payload), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise BackupError("The backup signature is invalid. The file was edited or came from another bot.")
        if payload.get("format") != BACKUP_FORMAT or payload.get("version") != BACKUP_VERSION:
            raise BackupError("This backup format is not supported.")
        if payload.get("user_id") != user_id:
            raise BackupError("This backup belongs to a different player.")

        saved = payload.get("account") or {}
        coins = _whole_number(saved.get("coins"), "coins")
        revision = _whole_number(saved.get("revision"), "revision")
        created_at = _whole_number(saved.get("created_at"), "created_at")
        last_daily = _whole_number(saved.get("last_daily", 0), "last_daily")
        player_id = saved.get("player_id")
        if not isinstance(player_id, str) or not player_id.startswith("SIM-") or not player_id[4:].isdigit():
            raise BackupError("The backup has an invalid player ID.")
        name = str(saved.get("name") or "")[:64]

        current = self.get(user_id)
        if current and revision < current["revision"]:
            raise BackupError(
                "This backup is older than your current account, so restoring it would undo your progress."
            )

        captain = payload.get("captain_stats")
        spectator = payload.get("spectator_stats")
        with self.database:
            taken = self.database.execute(
                "SELECT user_id FROM players WHERE player_id = ? AND user_id != ?", (player_id, user_id)
            ).fetchone()
            if taken:  # a fresh database handed this ID to somebody else in the meantime
                player_id = self._next_player_id()
            self.database.execute(
                "INSERT INTO players (user_id, player_id, name, coins, revision, created_at, last_daily) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(user_id) DO UPDATE SET "
                "player_id = excluded.player_id, name = excluded.name, coins = excluded.coins, "
                "revision = excluded.revision, created_at = excluded.created_at, "
                "last_daily = excluded.last_daily",
                (user_id, player_id, name, coins, revision, created_at, last_daily),
            )
            for table, columns, row in (
                ("captain_stats", CAPTAIN_COLUMNS, captain),
                ("spectator_stats", SPECTATOR_COLUMNS, spectator),
            ):
                if not isinstance(row, dict):
                    continue
                values = [_whole_number(row.get(column, 0), column) for column in columns]
                self.database.execute(
                    f"INSERT OR REPLACE INTO {table} (user_id, name, {', '.join(columns)}) "
                    f"VALUES (?, ?, {', '.join('?' for _ in columns)})",
                    (user_id, str(row.get("name") or name)[:64], *values),
                )
        return self.get(user_id)

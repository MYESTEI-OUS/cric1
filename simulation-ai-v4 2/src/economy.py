"""Simulation AI V4 economy: daily/hourly rewards, login streaks, gems and player cards.

Everything lives in the bot's SQLite database (the same one as the accounts) and every
change goes through one atomic UPDATE, so balances can never go negative and a restart
can never repeat a reward. Cooldowns are stored as timestamps, not kept in memory.
"""

from __future__ import annotations

import random
import sqlite3
import time

from .accounts import AccountStore
from .teams import TEAMS, player_ratings, player_role

DAY = 86400
RARITIES = ("common", "rare", "epic", "legendary")
RARITY_ICON = {"common": "⚪", "rare": "🔵", "epic": "🟣", "legendary": "🟡"}
RARITY_LABEL = {"common": "Common", "rare": "Rare", "epic": "Epic", "legendary": "Legendary"}
SELL_VALUE = {"common": 100, "rare": 400, "epic": 1500, "legendary": 6000}
# Overall rating needed for each tier.
RARITY_FLOOR = (("legendary", 90), ("epic", 85), ("rare", 78))

DAILY_BASE = 500
DAILY_STEP = 100
DAILY_STREAK_CAP = 14
HOURLY_COINS = 150
HOURLY_COOLDOWN = 3600
GSPIN_COOLDOWN = DAY
GSPIN_WEIGHTS = (65, 24, 9, 2)
STARTER_ROLES = (("WK", 1), ("BAT", 4), ("AR", 2), ("BOWL", 5))  # 12 starter cards

PACKS = {
    "free": {"label": "Free Pack", "icon": "📦", "cards": 3, "coins": 0, "gems": 0,
             "cooldown": 12 * 3600, "weights": (70, 22, 7, 1), "min": None},
    "standard": {"label": "Standard Pack", "icon": "🎁", "cards": 5, "coins": 2000, "gems": 0,
                 "cooldown": 0, "weights": (62, 26, 10, 2), "min": None},
    "premium": {"label": "Premium Pack", "icon": "💎", "cards": 5, "coins": 0, "gems": 30,
                "cooldown": 0, "weights": (30, 45, 20, 5), "min": "rare"},
}


# ---------------------------------------------------------------------- cards
def card_overall(name: str) -> int:
    batting, bowling = player_ratings(name)
    role = player_role(name)
    if role == "BOWL":
        return round(bowling)
    if role == "AR":
        return round((batting + bowling) / 2 + 4)
    return round(batting)


def rarity_for(overall: int) -> str:
    for rarity, floor in RARITY_FLOOR:
        if overall >= floor:
            return rarity
    return "common"


def card_rarity(name: str) -> str:
    return rarity_for(card_overall(name))


_POOL: dict[str, list[str]] = {}


def card_pool() -> dict[str, list[str]]:
    """Every player in every squad, grouped by rarity."""
    if not _POOL:
        names = sorted({n for team in TEAMS.values() for n in team["players"]})
        for rarity in RARITIES:
            _POOL[rarity] = []
        for name in names:
            _POOL[card_rarity(name)].append(name)
    return _POOL


def draw_card(weights: tuple, minimum: str | None = None, rng=random) -> str:
    pool = card_pool()
    start = RARITIES.index(minimum) if minimum else 0
    tiers = [r for r in RARITIES[start:] if pool[r]]
    tier_weights = [weights[RARITIES.index(r)] for r in tiers]
    if not any(tier_weights):  # e.g. only a guaranteed-minimum tier is allowed but carries no weight
        tier_weights = [1] * len(tiers)
    rarity = rng.choices(tiers, weights=tier_weights, k=1)[0]
    return rng.choice(pool[rarity])


def seconds_text(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes = rest // 60
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"


class EconomyStore:
    def __init__(self, database: sqlite3.Connection, accounts: AccountStore):
        self.database = database
        self.accounts = accounts

    # ------------------------------------------------------------------ plumbing
    def row(self, user_id: int) -> dict:
        columns = (
            "name", "coins", "gems", "streak", "best_streak", "last_login_day", "last_daily", "last_claim",
            "last_gspin", "last_pack", "team_name", "welcomed",
        )
        data = self.database.execute(
            f"SELECT {', '.join(columns)} FROM players WHERE user_id = ?", (user_id,)
        ).fetchone()
        if data is None:
            raise ValueError("No account yet. Send /start first.")
        return dict(zip(columns, data))

    def _apply(self, user_id: int, reason: str, coins: int = 0, gems: int = 0, **fields) -> None:
        """One atomic change. Must run inside a `with self.database:` block."""
        assignments = ["coins = coins + ?", "gems = gems + ?", "revision = revision + 1"]
        values: list = [coins, gems]
        for name, value in fields.items():
            assignments.append(f"{name} = ?")
            values.append(value)
        cursor = self.database.execute(
            f"UPDATE players SET {', '.join(assignments)} "
            "WHERE user_id = ? AND coins + ? >= 0 AND gems + ? >= 0",
            (*values, user_id, coins, gems),
        )
        if cursor.rowcount != 1:
            raise ValueError("Not enough coins or gems.")
        if coins:
            self.database.execute(
                "INSERT INTO transactions (user_id, amount, reason, created_at) VALUES (?, ?, ?, ?)",
                (user_id, coins, reason, int(time.time())),
            )

    def _grant(self, user_id: int, names: list[str]) -> list[bool]:
        """Add cards. Returns, for each, whether it was new to the collection."""
        flags = []
        for name in names:
            owned = self.database.execute(
                "SELECT qty FROM cards WHERE user_id = ? AND name = ?", (user_id, name)
            ).fetchone()
            flags.append(owned is None or owned[0] == 0)
            self.database.execute(
                "INSERT INTO cards (user_id, name, qty) VALUES (?, ?, 1) "
                "ON CONFLICT(user_id, name) DO UPDATE SET qty = qty + 1",
                (user_id, name),
            )
        return flags

    @staticmethod
    def _describe(names: list[str], new_flags: list[bool]) -> list[dict]:
        return [
            {"name": name, "rarity": card_rarity(name), "overall": card_overall(name),
             "role": player_role(name), "new": is_new}
            for name, is_new in zip(names, new_flags)
        ]

    # ------------------------------------------------------------------ login streak
    def login(self, user_id: int, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        today = int(now // DAY)
        with self.database:
            row = self.row(user_id)
            if row["last_login_day"] == today:
                return {"new_day": False, "streak": row["streak"], "reset": False}
            continues = row["last_login_day"] == today - 1
            streak = row["streak"] + 1 if continues else 1
            self._apply(
                user_id, "login", streak=streak, best_streak=max(row["best_streak"], streak),
                last_login_day=today,
            )
        return {"new_day": True, "streak": streak, "reset": row["last_login_day"] not in (0, today - 1)}

    def streak_reset_in(self, user_id: int, now: float | None = None) -> int:
        """Seconds left before the login streak is lost (0 when there is no streak to lose)."""
        now = time.time() if now is None else now
        today = int(now // DAY)
        last = self.row(user_id)["last_login_day"]
        if last == today:
            return int((today + 2) * DAY - now)
        if last == today - 1:
            return int((today + 1) * DAY - now)
        return 0

    # ------------------------------------------------------------------ rewards
    def welcome(self, user_id: int) -> list[dict] | None:
        """Give a brand-new (or pre-V4) player a 12-card starter squad, once."""
        with self.database:
            if self.row(user_id)["welcomed"]:
                return None
            pool = card_pool()["common"]
            chosen: list[str] = []
            for role, count in STARTER_ROLES:
                candidates = [n for n in pool if player_role(n) == role and n not in chosen]
                chosen.extend(random.sample(candidates, min(count, len(candidates))))
            flags = self._grant(user_id, chosen)
            self._apply(user_id, "welcome", welcomed=1)
        return self._describe(chosen, flags)

    def claim_daily(self, user_id: int, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        today = int(now // DAY)
        self.login(user_id, now)
        with self.database:
            row = self.row(user_id)
            if row["last_daily"] == today:
                return {"ok": False, "wait": int((today + 1) * DAY - now), "streak": row["streak"]}
            streak = max(1, row["streak"])
            coins = DAILY_BASE + DAILY_STEP * min(streak - 1, DAILY_STREAK_CAP)
            gems = 1 + (10 if streak % 7 == 0 else 0)
            self._apply(user_id, "daily reward", coins=coins, gems=gems, last_daily=today)
        return {"ok": True, "coins": coins, "gems": gems, "streak": streak, "milestone": streak % 7 == 0}

    def claim_hourly(self, user_id: int, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self.database:
            row = self.row(user_id)
            wait = row["last_claim"] + HOURLY_COOLDOWN - now
            if wait > 0:
                return {"ok": False, "wait": int(wait)}
            coins = HOURLY_COINS + 10 * min(row["streak"], 10)
            self._apply(user_id, "hourly claim", coins=coins, last_claim=int(now))
        return {"ok": True, "coins": coins}

    def gspin_wait(self, user_id: int, now: float | None = None) -> int:
        now = time.time() if now is None else now
        return max(0, int(self.row(user_id)["last_gspin"] + GSPIN_COOLDOWN - now))

    def gspin_pick(self, user_id: int, pick: int, now: float | None = None, rng=random) -> dict:
        """Lucky Card Pick: three face-down cards, the player keeps the one they choose."""
        now = time.time() if now is None else now
        if pick not in (1, 2, 3):
            raise ValueError("Pick card 1, 2 or 3.")
        with self.database:
            row = self.row(user_id)
            wait = row["last_gspin"] + GSPIN_COOLDOWN - now
            if wait > 0:
                return {"ok": False, "wait": int(wait)}
            names = [draw_card(GSPIN_WEIGHTS, rng=rng) for _ in range(3)]
            flags = self._grant(user_id, [names[pick - 1]])
            self._apply(user_id, "lucky card pick", last_gspin=int(now))
        cards = self._describe(names, [False] * 3)
        cards[pick - 1]["new"] = flags[0]
        return {"ok": True, "cards": cards, "picked": pick - 1}

    def pack_wait(self, user_id: int, kind: str, now: float | None = None) -> int:
        now = time.time() if now is None else now
        cooldown = PACKS[kind]["cooldown"]
        return max(0, int(self.row(user_id)["last_pack"] + cooldown - now)) if cooldown else 0

    def open_pack(self, user_id: int, kind: str, now: float | None = None, rng=random) -> dict:
        if kind not in PACKS:
            raise ValueError("Unknown pack.")
        pack = PACKS[kind]
        now = time.time() if now is None else now
        with self.database:
            row = self.row(user_id)
            if pack["cooldown"]:
                wait = row["last_pack"] + pack["cooldown"] - now
                if wait > 0:
                    return {"ok": False, "wait": int(wait), "reason": "cooldown"}
            if row["coins"] < pack["coins"] or row["gems"] < pack["gems"]:
                return {"ok": False, "reason": "funds"}
            names = [draw_card(pack["weights"], rng=rng) for _ in range(pack["cards"])]
            if pack["min"] and all(RARITIES.index(card_rarity(n)) < RARITIES.index(pack["min"]) for n in names):
                names[-1] = draw_card(pack["weights"], minimum=pack["min"], rng=rng)
            flags = self._grant(user_id, names)
            extra = {"last_pack": int(now)} if pack["cooldown"] else {}
            self._apply(user_id, f"{kind} pack", coins=-pack["coins"], gems=-pack["gems"], **extra)
        return {"ok": True, "cards": self._describe(names, flags), "pack": pack}

    # ------------------------------------------------------------------ collection
    def squad(self, user_id: int) -> list[dict]:
        rows = self.database.execute("SELECT name, qty FROM cards WHERE user_id = ? AND qty > 0", (user_id,)).fetchall()
        cards = [
            {"name": name, "qty": qty, "rarity": card_rarity(name), "overall": card_overall(name),
             "role": player_role(name)}
            for name, qty in rows
        ]
        return sorted(cards, key=lambda c: (-c["overall"], c["name"]))

    def squad_size(self, user_id: int) -> int:
        return self.database.execute(
            "SELECT COUNT(*) FROM cards WHERE user_id = ? AND qty > 0", (user_id,)
        ).fetchone()[0]

    def sell_duplicates(self, user_id: int) -> dict:
        with self.database:
            rows = self.database.execute(
                "SELECT name, qty FROM cards WHERE user_id = ? AND qty > 1", (user_id,)
            ).fetchall()
            coins = sum((qty - 1) * SELL_VALUE[card_rarity(name)] for name, qty in rows)
            count = sum(qty - 1 for _, qty in rows)
            if not count:
                return {"ok": False}
            self.database.execute("UPDATE cards SET qty = 1 WHERE user_id = ? AND qty > 1", (user_id,))
            self._apply(user_id, "sold duplicate cards", coins=coins)
        return {"ok": True, "count": count, "coins": coins}

    # ------------------------------------------------------------------ social
    def send_coins(self, sender: int, receiver: int, amount: int) -> dict:
        if sender == receiver:
            raise ValueError("You can't send coins to yourself.")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 1:
            raise ValueError("Send at least 1 coin.")
        if self.accounts.get(receiver) is None:
            raise ValueError("That player has no account yet. They need to send /start to me first.")
        with self.database:
            self._apply(sender, f"sent to {receiver}", coins=-amount)
            self._apply(receiver, f"received from {sender}", coins=amount)
        return {"ok": True, "balance": self.row(sender)["coins"]}

    def set_team_name(self, user_id: int, name: str) -> str:
        name = " ".join(name.split())
        if not 3 <= len(name) <= 24:
            raise ValueError("A team name needs 3 to 24 characters.")
        if any(ch in name for ch in "<>&"):
            raise ValueError("Please avoid the characters < > & in a team name.")
        with self.database:
            self.row(user_id)
            self._apply(user_id, "team name", team_name=name)
        return name

    def record(self, user_id: int) -> dict:
        row = self.database.execute(
            "SELECT wins, losses, ties, matches FROM captain_stats WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(zip(("wins", "losses", "ties", "matches"), row)) if row else {
            "wins": 0, "losses": 0, "ties": 0, "matches": 0}

    def top_coins(self, limit: int = 10) -> list[dict]:
        rows = self.database.execute(
            "SELECT name, coins FROM players ORDER BY coins DESC, name ASC LIMIT ?", (limit,)
        )
        return [{"name": name or "Player", "coins": coins} for name, coins in rows]

    def top_winners(self, limit: int = 10) -> list[dict]:
        rows = self.database.execute(
            "SELECT name, wins, losses FROM captain_stats WHERE matches > 0 "
            "ORDER BY wins DESC, losses ASC, name ASC LIMIT ?", (limit,),
        )
        return [{"name": name or "Player", "wins": wins, "losses": losses} for name, wins, losses in rows]

    def rank(self, user_id: int) -> dict:
        row = self.row(user_id)
        coin_rank = self.database.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE coins > ?", (row["coins"],)
        ).fetchone()[0]
        total = self.database.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        mine = self.record(user_id)
        win_rank = None
        if mine["matches"]:
            win_rank = self.database.execute(
                "SELECT COUNT(*) + 1 FROM captain_stats WHERE wins > ?", (mine["wins"],)
            ).fetchone()[0]
        return {"coin_rank": coin_rank, "win_rank": win_rank, "players": total}

    def badges(self, user_id: int) -> list[str]:
        row = self.row(user_id)
        record = self.record(user_id)
        squad = self.squad(user_id)
        earned = []
        if record["matches"]:
            earned.append("🏏 Debut — played a first match")
        if record["wins"] >= 10:
            earned.append("🏆 Winner — 10 match wins")
        if record["matches"] >= 50:
            earned.append("🎖 Veteran — 50 matches")
        if row["best_streak"] >= 7:
            earned.append("🔥 Dedicated — 7-day login streak")
        if len(squad) >= 50:
            earned.append("🎴 Collector — 50 different cards")
        if any(card["rarity"] == "legendary" for card in squad):
            earned.append("🟡 Legend Owner — owns a Legendary card")
        return earned

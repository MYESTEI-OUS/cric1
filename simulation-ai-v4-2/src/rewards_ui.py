"""Simulation AI V4: home dashboard, rewards and collection commands.

Added as a mixin so the V3 bot code stays untouched. It needs `self.reply`, `self.api`,
`self.button`, `self.player_label`, `self.accounts` and `self.economy` from TelegramBot.
"""

from __future__ import annotations

import html
import sqlite3
import time
from urllib.error import URLError

from .economy import (
    DAILY_BASE, DAILY_STEP, GSPIN_COOLDOWN, HOURLY_COINS, PACKS, RARITY_ICON, RARITY_LABEL, SELL_VALUE,
    seconds_text,
)

esc = html.escape
GOLD_LINE = "━━━━━━━━━━━━━━━━━━"
ROLE_ICON = {"BAT": "🏏", "BOWL": "🎳", "AR": "⚡", "WK": "🧤"}
SQUAD_PAGE = 12

COMMANDS_TEXT = (
    "📜 <b>ALL COMMANDS</b>\n" + GOLD_LINE + "\n\n"
    "🏠 <b>Home</b>\n/start · /commands · /howto · /help\n\n"
    "🏏 <b>Play</b>\n/playint · /playipl · /playbbl · /newmatch\n/vsbot · /vsbotipl · /vsbotbbl\n"
    "/cancel · /refresh · /scorecard · /toss\n\n"
    "⚙️ <b>Match settings (host)</b>\n/view · /commentary · /popups · /sledge\n\n"
    "🎁 <b>Rewards</b>\n/daily · /claim · /gspin · /openpack\n\n"
    "👤 <b>Player</b>\n/profile · /team · /setteam · /squad · /record · /rank · /badges · /balance · /inventory\n\n"
    "🪙 <b>Economy</b>\n/send · /sell\n\n"
    "🏆 <b>Boards</b>\n/stats · /leaderboard\n\n"
    "💾 <b>Account</b>\n/store · /restore\n\n"
    "✨ <b>Style</b>\n/emojiid"
)

HOWTO_TEXT = (
    "📘 <b>HOW TO PLAY</b>\n" + GOLD_LINE + "\n\n"
    "1️⃣ <b>Start</b> — send /start. You get a team, coins and a starter squad of 12 cards.\n\n"
    "2️⃣ <b>Collect rewards</b> — /daily every day keeps your 🔥 login streak and grows the reward. "
    "/claim pays out every hour, /gspin is a free Lucky Card Pick, /openpack opens card packs.\n\n"
    "3️⃣ <b>Play</b> — alone with /vsbot (private chat) or with a friend in a group using /playint, "
    "/playipl or /playbbl. First comes the 🪙 toss, then teams, overs, pitch and your XI.\n\n"
    "4️⃣ <b>During a match</b> — the batting captain picks an approach, the bowling captain picks a "
    "style and a bowler. ⚡ Pace, 🌀 Spin, 🎯 Swing and 🔥 Medium bowlers behave differently on "
    "different pitches and in different phases.\n\n"
    "5️⃣ <b>Grow</b> — win matches, collect cards, climb /leaderboard.\n\n"
    "💾 Free hosting can reset data, so send /store now and then to save a backup file.\n\n"
    "All commands: /commands"
)


class RewardsMixin:
    # ------------------------------------------------------------------ small helpers
    def team_label(self, user_id: int | None, fallback: str = "") -> str:
        """The player's registered team name, or a fallback (usually their captain name)."""
        if user_id:
            try:
                name = self.economy.row(user_id)["team_name"]
            except (ValueError, sqlite3.Error):
                name = ""
            if name:
                return name
        return fallback

    def edit_text(self, chat_id: int, message_id: int, text: str, keyboard: list | None = None) -> None:
        try:
            self.api("editMessageText", {
                "chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "HTML",
                "reply_markup": {"inline_keyboard": keyboard or []},
            })
        except RuntimeError as error:
            if "not modified" not in str(error).casefold():
                raise

    def new_players(self) -> set:
        return self.__dict__.setdefault("_new_players", set())

    def on_interaction(self, chat: dict, user: dict, command: str) -> None:
        """Runs on every message from a player: welcome gift, login streak, 'rewards ready' notice."""
        user_id = user.get("id")
        if not user_id:
            return
        if self.economy.welcome(user_id) is not None:
            self.new_players().add(user_id)  # their first dashboard gets the "Welcome to Simulation AI" greeting
        login = self.economy.login(user_id)
        if login["new_day"] and chat.get("type") == "private" and command not in ("start", "home", "daily"):
            self.reply(chat["id"], self.rewards_ready_text(user_id), parse_mode="HTML")

    # ------------------------------------------------------------------ texts
    def reward_status(self, user_id: int, now: float | None = None) -> list[tuple[str, str, int]]:
        """(label, command, seconds until ready) for each reward. 0 means ready now."""
        now = time.time() if now is None else now
        row = self.economy.row(user_id)
        today = int(now // 86400)
        return [
            ("📅 Daily reward", "/daily", 0 if row["last_daily"] != today else int((today + 1) * 86400 - now)),
            ("🎴 Lucky Card Pick", "/gspin", self.economy.gspin_wait(user_id, now)),
            ("⏰ Hourly claim", "/claim", max(0, int(row["last_claim"] + 3600 - now))),
            ("📦 Free Pack", "/openpack", self.economy.pack_wait(user_id, "free", now)),
        ]

    def rewards_ready_text(self, user_id: int) -> str:
        ready = [(label, command) for label, command, wait in self.reward_status(user_id) if wait == 0]
        streak = self.economy.row(user_id)["streak"]
        left = self.economy.streak_reset_in(user_id)
        lines = ["🎁 <b>Rewards ready for you!</b>", ""]
        lines += [f"• {label} — {command}" for label, command in ready] or ["• Nothing yet — check back soon!"]
        lines += ["", f"🔥 Your <b>{streak}-day</b> login streak resets in ~<b>{seconds_text(left)}</b>."]
        return "\n".join(lines)

    def dashboard_text(self, user: dict, new_player: bool = False) -> str:
        user_id = user["id"]
        row = self.economy.row(user_id)
        record = self.economy.record(user_id)
        name = esc(row["name"] or self.player_label(user))
        team = esc(row["team_name"] or f"{name} XI")
        greeting = "Welcome to Simulation AI" if new_player else "Welcome back"
        lines = [
            "🏏 <b>SIMULATION AI</b>", GOLD_LINE,
            f"👋 {greeting}, <b>{name}</b>!",
            f"🏟 Team <b>{team}</b>", "",
            f"🪙 Coins  <b>{row['coins']:,}</b>",
            f"💎 Gems  <b>{row['gems']:,}</b>",
            f"👥 Squad  <b>{self.economy.squad_size(user_id)} players</b>",
            f"🏏 Record  <b>{record['wins']} W / {record['losses']} L</b>",
            f"🔥 Login streak  <b>{row['streak']} days</b>", "",
            "🎁 <b>Ready for you now</b>",
        ]
        waiting = []
        for label, command, wait in self.reward_status(user_id):
            if wait == 0:
                lines.append(f"• {label} — {command}")
            else:
                waiting.append(f"⏳ {label} in {seconds_text(wait)}")
        if len(lines) and lines[-1] == "🎁 <b>Ready for you now</b>":
            lines.append("• Nothing right now — come back soon!")
        lines += waiting
        lines += ["", "All commands: /commands · Guide: /howto"]
        if new_player:
            lines += ["", "🎴 <i>Your starter squad of 12 cards is waiting — see /squad.</i>"]
        return "\n".join(lines)

    def dashboard_keyboard(self, user_id: int) -> list:
        return [
            [self.button("📅 Daily", "eco:daily"), self.button("⏰ Claim", "eco:claim")],
            [self.button("🎴 Lucky Pick", "eco:gspin"), self.button("📦 Packs", "eco:packs")],
            [self.button("👥 Squad", "eco:squad"), self.button("🏆 Leaders", "eco:leaders")],
            [self.button("📜 Commands", "eco:commands"), self.button("📘 How to play", "eco:howto")],
        ]

    @staticmethod
    def card_line(card: dict) -> str:
        new = " 🆕" if card.get("new") else ""
        qty = f" ×{card['qty']}" if card.get("qty", 1) > 1 else ""
        return (
            f"{RARITY_ICON[card['rarity']]} {ROLE_ICON.get(card['role'], '🏏')} <b>{esc(card['name'])}</b>"
            f" — {card['overall']} · {RARITY_LABEL[card['rarity']]}{qty}{new}"
        )

    # ------------------------------------------------------------------ commands
    def handle_reward_command(self, command: str, chat: dict, user: dict, message: dict, args: str) -> bool:
        """Handle a V4 command. Returns False if `command` is not one of them."""
        chat_id = chat["id"]
        user_id = user.get("id")
        if command not in REWARD_COMMANDS:
            return False
        if not user_id:
            self.reply(chat_id, "I couldn't identify you. Please try again from your own account.")
            return True
        try:
            self.accounts.ensure(user_id, self.player_label(user))
            getattr(self, f"cmd_{command}")(chat, user, message, args)
        except ValueError as error:
            self.reply(chat_id, f"⚠️ {esc(str(error))}", parse_mode="HTML")
        return True

    def cmd_start(self, chat, user, message, args):
        was_new = user["id"] in self.new_players()
        self.new_players().discard(user["id"])
        if self.economy.welcome(user["id"]) is not None:
            was_new = True
        self.reply(
            chat["id"], self.dashboard_text(user, new_player=was_new),
            self.dashboard_keyboard(user["id"]), parse_mode="HTML",
        )

    cmd_home = cmd_start

    def cmd_commands(self, chat, user, message, args):
        self.reply(chat["id"], COMMANDS_TEXT, parse_mode="HTML")

    def cmd_howto(self, chat, user, message, args):
        self.reply(chat["id"], HOWTO_TEXT, parse_mode="HTML")

    def cmd_daily(self, chat, user, message, args):
        result = self.economy.claim_daily(user["id"])
        if not result["ok"]:
            self.reply(
                chat["id"],
                f"📅 You already claimed today's reward.\nNext one in <b>{seconds_text(result['wait'])}</b> · "
                f"🔥 streak <b>{result['streak']}</b>",
                parse_mode="HTML",
            )
            return
        bonus = "\n🎉 <b>7-day streak bonus!</b> +10 💎" if result["milestone"] else ""
        nxt = DAILY_BASE + DAILY_STEP * min(result["streak"], 14)
        self.reply(
            chat["id"],
            "📅 <b>DAILY REWARD</b>\n" + GOLD_LINE + f"\n🪙 +<b>{result['coins']:,}</b> coins\n"
            f"💎 +<b>{result['gems']}</b> gems\n🔥 Login streak: <b>{result['streak']}</b> days{bonus}\n\n"
            f"Tomorrow: 🪙 {nxt:,}",
            parse_mode="HTML",
        )

    def cmd_claim(self, chat, user, message, args):
        result = self.economy.claim_hourly(user["id"])
        if not result["ok"]:
            self.reply(chat["id"], f"⏰ Hourly claim ready in <b>{seconds_text(result['wait'])}</b>.", parse_mode="HTML")
            return
        self.reply(
            chat["id"],
            f"⏰ <b>HOURLY CLAIM</b>\n🪙 +<b>{result['coins']:,}</b> coins\nCome back in 1 hour!",
            parse_mode="HTML",
        )

    def cmd_gspin(self, chat, user, message, args):
        wait = self.economy.gspin_wait(user["id"])
        if wait:
            self.reply(chat["id"], f"🎴 Your next Lucky Card Pick is in <b>{seconds_text(wait)}</b>.", parse_mode="HTML")
            return
        uid = user["id"]
        self.reply(
            chat["id"],
            "🎴 <b>LUCKY CARD PICK</b>\n" + GOLD_LINE + "\nThree cards lie face down.\n👇 Pick one — you keep it!",
            [[self.button(f"🎴 Card {n}", f"gs:{uid}:{n}") for n in (1, 2, 3)]],
            parse_mode="HTML",
        )

    def cmd_openpack(self, chat, user, message, args):
        uid = user["id"]
        lines = ["📦 <b>CARD PACKS</b>", GOLD_LINE]
        buttons = []
        for kind, pack in PACKS.items():
            cost = "FREE" if not (pack["coins"] or pack["gems"]) else (
                f"🪙 {pack['coins']:,}" if pack["coins"] else f"💎 {pack['gems']}")
            extra = ""
            if pack["cooldown"]:
                wait = self.economy.pack_wait(uid, kind)
                extra = f" · ⏳ {seconds_text(wait)}" if wait else " · ✅ ready"
            guarantee = " · Rare+ guaranteed" if pack["min"] else ""
            lines.append(f"{pack['icon']} <b>{pack['label']}</b> — {pack['cards']} cards · {cost}{extra}{guarantee}")
            buttons.append([self.button(f"{pack['icon']} {pack['label']} ({cost})", f"pk:{uid}:{kind}")])
        self.reply(chat["id"], "\n".join(lines), buttons, parse_mode="HTML")

    def cmd_balance(self, chat, user, message, args):
        row = self.economy.row(user["id"])
        self.reply(chat["id"], f"🪙 Coins <b>{row['coins']:,}</b>\n💎 Gems <b>{row['gems']:,}</b>", parse_mode="HTML")

    def cmd_inventory(self, chat, user, message, args):
        uid = user["id"]
        row = self.economy.row(uid)
        squad = self.economy.squad(uid)
        by_rarity = {r: sum(1 for c in squad if c["rarity"] == r) for r in RARITY_LABEL}
        extras = sum(c["qty"] - 1 for c in squad)
        tiers = " · ".join(f"{RARITY_ICON[r]} {n}" for r, n in by_rarity.items())
        self.reply(
            chat["id"],
            "🎒 <b>INVENTORY</b>\n" + GOLD_LINE + f"\n🪙 Coins <b>{row['coins']:,}</b>\n💎 Gems <b>{row['gems']:,}</b>\n"
            f"🎴 Cards <b>{len(squad)}</b> ({tiers})\n♻️ Duplicates to sell <b>{extras}</b> — /sell",
            parse_mode="HTML",
        )

    def squad_page(self, user_id: int, page: int) -> tuple[str, list]:
        squad = self.economy.squad(user_id)
        pages = max(1, -(-len(squad) // SQUAD_PAGE))
        page = max(0, min(page, pages - 1))
        chunk = squad[page * SQUAD_PAGE:(page + 1) * SQUAD_PAGE]
        lines = [f"👥 <b>YOUR SQUAD</b> · {len(squad)} players · page {page + 1}/{pages}", GOLD_LINE]
        lines += [self.card_line(card) for card in chunk] or ["No cards yet — try /openpack or /gspin!"]
        nav = []
        if page > 0:
            nav.append(self.button("⬅️ Prev", f"sq:{user_id}:{page - 1}"))
        if page < pages - 1:
            nav.append(self.button("Next ➡️", f"sq:{user_id}:{page + 1}"))
        return "\n".join(lines), [nav] if nav else []

    def cmd_squad(self, chat, user, message, args):
        text, keyboard = self.squad_page(user["id"], 0)
        self.reply(chat["id"], text, keyboard, parse_mode="HTML")

    cmd_cards = cmd_collection = cmd_squad

    def cmd_team(self, chat, user, message, args):
        uid = user["id"]
        row = self.economy.row(uid)
        squad = self.economy.squad(uid)
        best = squad[:11]
        lines = [
            f"🏟 <b>{esc(row['team_name'] or self.player_label(user) + ' XI')}</b>", GOLD_LINE,
            f"👥 Squad: <b>{len(squad)}</b> players",
        ]
        if best:
            lines.append(f"⭐ Team rating: <b>{round(sum(c['overall'] for c in best) / len(best))}</b>")
            lines += ["", "<b>Top XI by rating</b>"] + [self.card_line(card) for card in best]
        lines += ["", "Rename your team with <code>/setteam Your Team Name</code>"]
        self.reply(chat["id"], "\n".join(lines), parse_mode="HTML")

    def cmd_setteam(self, chat, user, message, args):
        if not args.strip():
            self.reply(chat["id"], "✏️ Use <code>/setteam Your Team Name</code> (3 to 24 characters).", parse_mode="HTML")
            return
        name = self.economy.set_team_name(user["id"], args)
        self.reply(chat["id"], f"✅ Your team is now <b>{esc(name)}</b>!", parse_mode="HTML")

    def cmd_record(self, chat, user, message, args):
        record = self.economy.record(user["id"])
        played = record["matches"]
        percent = f"{record['wins'] * 100 / played:.0f}%" if played else "—"
        self.reply(
            chat["id"],
            "🏏 <b>MATCH RECORD</b>\n" + GOLD_LINE + f"\n✅ Wins <b>{record['wins']}</b>\n❌ Losses <b>{record['losses']}</b>\n"
            f"🤝 Ties <b>{record['ties']}</b>\n📊 Played <b>{played}</b> · Win rate <b>{percent}</b>",
            parse_mode="HTML",
        )

    def cmd_rank(self, chat, user, message, args):
        rank = self.economy.rank(user["id"])
        lines = ["🏅 <b>YOUR RANK</b>", GOLD_LINE,
                 f"🪙 Coins: <b>#{rank['coin_rank']}</b> of {rank['players']} players"]
        lines.append(
            f"🏆 Wins: <b>#{rank['win_rank']}</b>" if rank["win_rank"] else "🏆 Wins: play a match to get ranked"
        )
        self.reply(chat["id"], "\n".join(lines), parse_mode="HTML")

    def cmd_badges(self, chat, user, message, args):
        earned = self.economy.badges(user["id"])
        self.reply(
            chat["id"],
            "🎖 <b>BADGES</b>\n" + GOLD_LINE + "\n" + ("\n".join(earned) if earned else "No badges yet — play a match!"),
            parse_mode="HTML",
        )

    def cmd_leaderboard(self, chat, user, message, args):
        medals = ["🥇", "🥈", "🥉"] + ["🔹"] * 7
        coins = self.economy.top_coins(10)
        wins = self.economy.top_winners(10)
        lines = ["🏆 <b>LEADERBOARD</b>", GOLD_LINE, "🪙 <b>Richest players</b>"]
        lines += [f"{medals[i]} {esc(p['name'])} — {p['coins']:,}" for i, p in enumerate(coins)] or ["—"]
        lines += ["", "🏏 <b>Most wins</b>"]
        lines += [f"{medals[i]} {esc(p['name'])} — {p['wins']} W / {p['losses']} L" for i, p in enumerate(wins)] or ["—"]
        self.reply(chat["id"], "\n".join(lines), parse_mode="HTML")

    def cmd_sell(self, chat, user, message, args):
        uid = user["id"]
        extras = [c for c in self.economy.squad(uid) if c["qty"] > 1]
        if not extras:
            self.reply(chat["id"], "♻️ You have no duplicate cards to sell.")
            return
        total = sum((c["qty"] - 1) * SELL_VALUE[c["rarity"]] for c in extras)
        count = sum(c["qty"] - 1 for c in extras)
        self.reply(
            chat["id"],
            f"♻️ <b>SELL DUPLICATES</b>\nYou have <b>{count}</b> spare cards worth 🪙 <b>{total:,}</b>.\n"
            "One copy of every player is always kept.",
            [[self.button(f"✅ Sell for 🪙 {total:,}", f"sell:{uid}"), self.button("✖️ Cancel", f"sell-no:{uid}")]],
            parse_mode="HTML",
        )

    def cmd_send(self, chat, user, message, args):
        parts = args.split()
        target = (message.get("reply_to_message") or {}).get("from") or {}
        try:
            if target.get("id") and len(parts) == 1:
                receiver, amount = target["id"], int(parts[0].replace(",", ""))
            elif len(parts) == 2:
                receiver, amount = int(parts[0]), int(parts[1].replace(",", ""))
            else:
                raise ValueError
        except ValueError:
            self.reply(
                chat["id"],
                "🪙 Reply to a player's message with <code>/send 500</code>, or use "
                "<code>/send &lt;their id&gt; 500</code> (they can find their id with /myid).",
                parse_mode="HTML",
            )
            return
        result = self.economy.send_coins(user["id"], receiver, amount)
        self.reply(
            chat["id"], f"✅ Sent 🪙 <b>{amount:,}</b>. Your balance: 🪙 <b>{result['balance']:,}</b>", parse_mode="HTML"
        )

    # ------------------------------------------------------------------ buttons
    def handle_reward_callback(self, callback_id: str, data: str, chat: dict, message: dict, user: dict) -> bool:
        """Handle V4 buttons (dashboard, card pick, packs, squad pages, selling)."""
        prefix = data.split(":", 1)[0]
        if prefix not in ("eco", "gs", "pk", "sq", "sell", "sell-no"):
            return False
        chat_id, message_id, user_id = chat["id"], message.get("message_id"), user.get("id")
        try:
            self.accounts.ensure(user_id, self.player_label(user))
            if prefix == "eco":
                action = data.partition(":")[2]
                command = {"daily": "daily", "claim": "claim", "gspin": "gspin", "packs": "openpack",
                           "squad": "squad", "leaders": "leaderboard", "commands": "commands",
                           "howto": "howto"}.get(action)
                if command:
                    getattr(self, f"cmd_{command}")(chat, user, {}, "")
                return True
            _, owner, rest = (data.split(":", 2) + [""])[:3]
            if str(user_id) != owner:
                self.answer_callback(callback_id, "This menu belongs to another player. Send the command yourself!")
                return True
            if prefix == "gs":
                result = self.economy.gspin_pick(user_id, int(rest))
                if not result["ok"]:
                    self.answer_callback(callback_id, f"Next Lucky Card Pick in {seconds_text(result['wait'])}.")
                    return True
                lines = ["🎴 <b>LUCKY CARD PICK</b>", GOLD_LINE]
                for index, card in enumerate(result["cards"]):
                    mark = "👉 " if index == result["picked"] else "▫️ "
                    lines.append(mark + self.card_line(card))
                lines += ["", "✅ Added to your squad! Come back in 24h."]
                self.edit_text(chat_id, message_id, "\n".join(lines), [[self.button("👥 Squad", "eco:squad")]])
            elif prefix == "pk":
                result = self.economy.open_pack(user_id, rest)
                if not result["ok"]:
                    why = (f"That pack is ready in {seconds_text(result['wait'])}." if result["reason"] == "cooldown"
                           else "You don't have enough coins or gems for that pack.")
                    self.answer_callback(callback_id, why)
                    return True
                pack = result["pack"]
                lines = [f"{pack['icon']} <b>{pack['label'].upper()} OPENED</b>", GOLD_LINE]
                lines += [self.card_line(card) for card in result["cards"]]
                self.edit_text(
                    chat_id, message_id, "\n".join(lines),
                    [[self.button("📦 More packs", "eco:packs"), self.button("👥 Squad", "eco:squad")]],
                )
            elif prefix == "sq":
                text, keyboard = self.squad_page(user_id, int(rest))
                self.edit_text(chat_id, message_id, text, keyboard)
            elif prefix == "sell":
                result = self.economy.sell_duplicates(user_id)
                text = (f"✅ Sold <b>{result['count']}</b> spare cards for 🪙 <b>{result['coins']:,}</b>."
                        if result["ok"] else "♻️ No duplicates left to sell.")
                self.edit_text(chat_id, message_id, text)
            else:  # sell-no
                self.edit_text(chat_id, message_id, "✖️ Cancelled. Nothing was sold.")
        except (ValueError, sqlite3.Error, RuntimeError, URLError, TimeoutError) as error:
            self.answer_callback(callback_id, str(error))
        return True


REWARD_COMMANDS = {
    "start", "home", "commands", "howto", "daily", "claim", "gspin", "openpack", "balance", "inventory",
    "squad", "cards", "collection", "team", "setteam", "record", "rank", "badges", "leaderboard", "sell", "send",
}

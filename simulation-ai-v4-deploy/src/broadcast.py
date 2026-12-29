"""Simulation AI V4: the live broadcast scoreboard and its match controls.

One message holds the whole interface. After every ball the same message is edited; after
every over it is sent again at the bottom of the chat and the old one is deleted. The match
state lives in the game dict, never in the messages, so deleting or editing them is safe.

Added as a mixin: the V3 "classic" scorecard is untouched and can be switched back on with /view.
"""

from __future__ import annotations

import html

from .game import BOWLER_TYPES, PHASE_LABEL, format_overs, match_phase, partnership_bonus
from .teams import PITCHES, TEAMS, bat_rating, bowl_rating, bowling_type

esc = html.escape
GOLD = "━━━━━━━━━━━━━━━━━━"
PITCH_ICON = {"balanced": "⚖️", "batting": "🏏", "green": "🌱", "spin": "🌀"}
# Scoring symbols for the "last over" line. Telegram Premium emoji can replace any of these.
BALL_SYMBOL = {"0": "⚪", "1": "➊", "2": "➋", "3": "➌", "4": "4️⃣", "5": "5️⃣", "6": "6️⃣",
               "W": "💀", "Wd": "🚨", "Nb": "🚨", "B": "🟢"}


def short_name(name: str, width: int = 12) -> str:
    """'Virat Kohli' -> 'V Kohli'."""
    parts = name.split()
    text = name if len(parts) < 2 else f"{parts[0][0]} {parts[-1]}"
    return text if len(text) <= width else text[:width - 1] + "…"


def overs_text(balls: int) -> str:
    return str(balls // 6) if balls % 6 == 0 else format_overs(balls)


def pretty_balls(tokens: list[str]) -> str:
    return " ".join(BALL_SYMBOL.get(token, token) for token in tokens)


def code_rows(rows: list[str]) -> str:
    return "\n".join(f"<code>{row}</code>" for row in rows)


class BroadcastMixin:
    # ------------------------------------------------------------------ over bookkeeping
    @staticmethod
    def note_token(game: dict, token: str) -> None:
        game["innings"].setdefault("cur_over_tokens", []).append(token)

    @staticmethod
    def flush_over(game: dict) -> None:
        """Called once when an over finishes: freeze its symbols and commentary for the next screen."""
        innings = game["innings"]
        innings["last_over_tokens"] = list(innings.get("cur_over_tokens") or [])
        innings["cur_over_tokens"] = []
        innings["over_commentary"] = [dict(item) for item in (innings.get("commentary") or [])[-8:]]

    # ------------------------------------------------------------------ text
    def innings_label(self, game: dict) -> str:
        number = game["innings_number"]
        if number >= 3:
            return "Super Over"
        return f"Innings {number}"

    def team_line(self, game: dict, side: str) -> tuple[str, str]:
        team = TEAMS[game["teams"][side]]
        return team.get("logo", "🏏"), team["name"]

    def broadcast_text(self, game: dict, compact: bool = False) -> str:
        innings = game["innings"]
        match = innings["match"]
        side = game["batting_side"]
        bowl_side = self.bowling_side(game)
        bat_logo, bat_name = self.team_line(game, side)
        bowl_logo, bowl_name = self.team_line(game, bowl_side)
        overs = game["overs_limit"]
        balls = match["balls"]
        crr = match["score"] * 6 / balls if balls else 0.0
        phase = match_phase(balls, overs)
        pitch = PITCHES[game["pitch"]]["name"]

        lines = [
            f"🏏 <b>SIMULATION AI</b> · {self.innings_label(game)} · <b>{PHASE_LABEL[phase]}</b>",
            f"{PITCH_ICON.get(game['pitch'], '🏟')} {esc(pitch)}  ·  🆔 Match #{game.get('match_id', '—')}",
            GOLD,
            f"🟡 <b>{bat_logo} {esc(bat_name.upper())}   {match['score']}/{match['wickets']}</b>  "
            f"({overs_text(balls)}/{overs})",
        ]
        if game.get("target"):
            needed = max(0, game["target"] - match["score"])
            left = max(0, overs * 6 - balls)
            rrr = needed * 6 / left if left else 0.0
            first = (game.get("results") or [None])[0]
            if first and game["innings_number"] == 2:
                lines.append(
                    f"vs {bowl_logo} {esc(bowl_name)} {first['score']}/{first['wickets']} "
                    f"({overs_text(first['balls'])})"
                )
            lines.append(
                f"🎯 Target <b>{game['target']}</b> · need <b>{needed}</b> off <b>{left}</b> · "
                f"⚡ CRR <b>{crr:.2f}</b> · 📈 RRR <b>{rrr:.2f}</b>"
            )
        else:
            lines.append(f"vs {bowl_logo} {esc(bowl_name)} — Yet to bat")
            lines.append(f"⚡ CRR <b>{crr:.2f}</b>     📊 Projected <b>{round(crr * overs)}</b>")

        if game["stage"] == "live":
            for alert in innings.get("milestone_alert") or []:
                lines.append(f"🎉 <b>{esc(alert)}</b>")
        if game.get("sim_mode") != "over" and innings.get("last_ball"):
            lines.append(f"💥 {esc(innings['last_ball'])}")

        # ---- batting
        lines += ["", f"🏏 <b>{esc(bat_name)} · Bat</b>"]
        header = f"{'BATTER':<12}{'R':>4}{'B':>4}{'4s':>4}{'6s':>3}{'SR':>5}"
        rows = [header]
        icons = []
        for index in (innings["striker"], innings["non_striker"]):
            batter = innings["batters"][index]
            mark = "*" if index == innings["striker"] and not batter["out"] else " "
            strike = batter["runs"] * 100 / batter["balls"] if batter["balls"] else 0
            rows.append(
                f"{short_name(batter['name'], 11) + mark:<12}{batter['runs']:>4}{batter['balls']:>4}"
                f"{batter['fours']:>4}{batter['sixes']:>3}{strike:>5.0f}"
            )
            icons.append("💯" if batter["runs"] >= 100 else ("🔥" if batter["runs"] >= 50 else "🔹"))
        lines.append(f"{icons[0]}{icons[1]}\n" + code_rows(rows))
        partnership = innings.get("partnership") or {"runs": 0, "balls": 0}
        bonus = round(partnership_bonus(partnership["runs"]) * 100)
        bonus_text = f" · ✨ +{bonus}% scoring bonus" if bonus else ""
        lines.append(f"🤝 Partnership <b>{partnership['runs']}</b> ({partnership['balls']}){bonus_text}")

        # ---- bowling
        last_tokens = innings.get("last_over_tokens") or []
        last_text = f"   Last over: {pretty_balls(last_tokens)}" if last_tokens else ""
        lines += ["", f"🎳 <b>{esc(bowl_name)} · Bowl</b>{last_text}"]
        quota = self.bowler_quota(game)
        shown: list[str] = []
        current = innings.get("last_bowler") or innings.get("last_over_bowler")
        for name in (innings.get("last_over_bowler"), current):
            if name and name not in shown and name in innings["bowlers"]:
                shown.append(name)
        if shown:
            rows = [f"{'BOWLER':<13}{'O':>5}{'R':>4}{'W':>3}{'ECON':>7}"]
            for name in shown[:2]:
                stats = innings["bowlers"][name]
                economy = stats["runs"] * 6 / stats["balls"] if stats["balls"] else 0.0
                kind = BOWLER_TYPES[bowling_type(name)]["icon"]
                rows.append(
                    f"{kind}{short_name(name, 11):<12}{overs_text(stats['balls']):>5}{stats['runs']:>4}"
                    f"{stats['wickets']:>3}{economy:>7.2f}"
                )
            lines.append(code_rows(rows))
        else:
            lines.append("<i>No overs bowled yet</i>")

        if not compact:
            bowled = [(name, stats) for name, stats in innings["bowlers"].items() if stats["balls"]]
            if bowled:
                rows = [f"{'BOWLER':<17}{'O':>5}{'R':>4}{'W':>3}{'ECON':>7}{'LEFT':>5}"]
                for name, stats in bowled:
                    economy = stats["runs"] * 6 / stats["balls"]
                    left = max(0, quota - self.overs_bowled(innings, name))
                    label = f"{short_name(name, 10)} ({bowl_rating(name)})"
                    rows.append(
                        f"{label:<17}{overs_text(stats['balls']):>5}{stats['runs']:>4}{stats['wickets']:>3}"
                        f"{economy:>7.2f}{left:>5}"
                    )
                lines.append(
                    f"<blockquote expandable>🎳 <b>Bowlers ({len(bowled)}) — tap to expand</b>\n"
                    + code_rows(rows) + "</blockquote>"
                )
            commentary = innings.get("over_commentary") or []
            if commentary:
                body = "\n".join(esc(item["text"]) for item in commentary)
                lines.append(f"<blockquote expandable>🎙 <b>Commentary — last over</b>\n{body}</blockquote>")

        lines.extend(self.broadcast_prompt(game))
        return "\n".join(lines)

    def broadcast_prompt(self, game: dict) -> list[str]:
        if game["stage"] != "live":
            if game["stage"] == "innings_break":
                match = game["innings"]["match"]
                return ["", f"✅ Innings complete: <b>{match['score']}/{match['wickets']}</b>. "
                            "The other captain will chase."]
            return []
        innings = game["innings"]
        batting_turn = game["phase"] in ("bat", "drs")
        active = game["batting_side"] if batting_turn else self.bowling_side(game)
        captain = esc(game["captain_names"][active])
        lines = ["", GOLD]
        if game["phase"] == "drs":
            pending = innings.get("drs_pending") or {}
            lines.append(
                f"📺 <b>OUT!</b> {esc(pending.get('batter', ''))} is given out <i>({esc(pending.get('how', ''))})</i>"
            )
            lines.append(f"📺 <b>{captain}</b>, review the decision? {innings.get('reviews_left', 0)} review(s) left")
        elif game["phase"] == "pick_bowler":
            over_number = innings["match"]["balls"] // 6 + 1
            lines.append(f"🎳 <b>{captain}</b>, pick your bowler for over {over_number}:")
            lines.append("⭐ rating · (overs bowled/max) · ⚡ pace 🌀 spin 🎯 swing 🔥 medium")
        else:
            note = " (applies to the whole over)" if game.get("sim_mode") == "over" else ""
            if game["phase"] == "bat":
                lines.append(f"🏏 <b>{captain}</b>, choose your batting approach:{note}")
            else:
                lines.append(f"🎳 <b>{captain}</b>, choose your bowling style:{note}")
        return lines

    # ------------------------------------------------------------------ buttons
    def control_rows(self, game: dict) -> list:
        return [
            [self.button("⚙️ Manage match", "mg:open"), self.button("👁 View Match", "iv:view")],
            [self.button("🔄 Impact Player", "ip:open"), self.button("🏏 Manage Batting", "mb:open")],
        ]

    # ------------------------------------------------------------------ temporary messages
    def track_temporary(self, game: dict, message_id: int | None) -> None:
        if message_id:
            game.setdefault("temp_messages", []).append(message_id)

    def clear_temporary(self, game: dict) -> None:
        for message_id in game.pop("temp_messages", []) or []:
            try:
                self.api("deleteMessage", {"chat_id": game["chat_id"], "message_id": message_id})
            except Exception as error:  # a message that is already gone is fine
                print(f"Could not delete a temporary message: {error}")

    # ------------------------------------------------------------------ callbacks
    def handle_control_callback(self, callback_id: str, data: str, game: dict, user_id: int) -> bool:
        """Buttons under the live scoreboard. Returns False for other callbacks."""
        prefix = data.split(":", 1)[0]
        if prefix not in ("mg", "iv", "ip", "mb"):
            return False
        if game.get("stage") != "live":
            self.answer_callback(callback_id, "These controls work during a live innings.")
            return True
        action = data.partition(":")[2]
        if prefix == "mg":
            self.control_manage(callback_id, action, game, user_id)
        elif prefix == "iv":
            self.answer_callback(callback_id)
            if not self.send_scorecard_png(game, "📸 Scorecard so far", temporary=True):
                self.answer_callback(callback_id, "I could not create the scorecard picture right now.")
        elif prefix == "ip":
            self.control_impact(callback_id, action, game, user_id)
        else:
            self.control_batting(callback_id, action, game, user_id)
        return True

    # ---- manage match
    def manage_menu(self, game: dict) -> tuple[str, list]:
        def state(flag: str) -> str:
            return "ON ✅" if game.get(flag) else "OFF 🤐"

        view = "Broadcast" if game.get("ui", "broadcast") == "broadcast" else "Classic"
        text = (
            "⚙️ <b>MANAGE MATCH</b>\n" + GOLD + "\n"
            f"🖥 Scoreboard style: <b>{view}</b>\n"
            f"🎙 Live commentary (classic view): <b>{state('show_commentary')}</b>\n"
            f"🔔 Extra pop-ups: <b>{state('show_popups')}</b>\n\n"
            "<i>Host only. Changes apply immediately.</i>"
        )
        if game.get("sim_mode") == "over":
            switch = self.button("🎯 Switch to ball by ball", "sim-mode:ball")
        else:
            switch = self.button("⚡ Switch to over by over", "sim-mode:over")
        keyboard = [
            [switch],
            [self.bowler_mode_button(game)],
            [self.button("🎙 Commentary on/off", "mg:commentary"), self.button("🔔 Pop-ups on/off", "mg:popups")],
            [self.button("🖥 Broadcast / Classic view", "mg:view")],
            [self.button("⬅️ Back to the match", "mg:back")],
        ]
        return text, keyboard

    def control_manage(self, callback_id: str, action: str, game: dict, user_id: int) -> None:
        if action in ("open", "back"):
            self.answer_callback(callback_id)
            if action == "open":
                text, keyboard = self.manage_menu(game)
                self.edit(game, text, keyboard, parse_mode="HTML")
            else:
                self.render_scorecard(game)
            return
        if user_id != game.get("host"):
            self.answer_callback(callback_id, "Only the match host can change these settings.")
            return
        self.answer_callback(callback_id)
        if action == "commentary":
            game["show_commentary"] = not game.get("show_commentary", False)
        elif action == "popups":
            game["show_popups"] = not game.get("show_popups", False)
        elif action == "view":
            game["ui"] = "classic" if game.get("ui", "broadcast") == "broadcast" else "broadcast"
        text, keyboard = self.manage_menu(game)
        self.edit(game, text, keyboard, parse_mode="HTML")

    # ---- manage batting (batting captain: choose who walks in next)
    def control_batting(self, callback_id: str, action: str, game: dict, user_id: int) -> None:
        innings = game["innings"]
        side = game["batting_side"]
        if game["captains"].get(side) != user_id:
            self.answer_callback(callback_id, "Only the batting captain can manage the batting order.")
            return
        waiting = list(range(innings["next_batter"], len(innings["batters"])))
        if action == "back":
            self.answer_callback(callback_id)
            self.render_scorecard(game)
            return
        if action.startswith("set:"):
            position = int(action.partition(":")[2])
            if position not in waiting:
                self.answer_callback(callback_id, "That batter has already been in.")
                return
            batters = innings["batters"]
            batters[innings["next_batter"]], batters[position] = batters[position], batters[innings["next_batter"]]
            self.answer_callback(callback_id)
            innings["milestone_alert"] = [f"Batting order: {batters[innings['next_batter']]['name']} will bat next"]
            self.render_scorecard(game)
            return
        if not waiting:
            self.answer_callback(callback_id, "Everyone has batted or is at the crease.")
            return
        self.answer_callback(callback_id)
        lines = ["🏏 <b>MANAGE BATTING</b>", GOLD, "Choose who walks in <b>next</b>:"]
        buttons = [
            self.button(f"{short_name(innings['batters'][i]['name'], 16)} ⭐{bat_rating(innings['batters'][i]['name'])}",
                        f"mb:set:{i}")
            for i in waiting
        ]
        rows = [buttons[k:k + 2] for k in range(0, len(buttons), 2)]
        rows.append([self.button("⬅️ Back to the match", "mb:back")])
        self.edit(game, "\n".join(lines), rows, parse_mode="HTML")

    # ---- impact player
    def impact_candidates(self, game: dict, side: str) -> list[tuple[int, str]]:
        """(lineup slot, name) of XI players who can still be swapped out."""
        innings = game["innings"]
        roster = TEAMS[game["teams"][side]]["players"]
        lineup = game["lineups"][side]
        names = [roster[index] for index in lineup]
        if side == game["batting_side"]:
            waiting = {innings["batters"][i]["name"] for i in range(innings["next_batter"], len(innings["batters"]))}
            return [(slot, name) for slot, name in enumerate(names) if name in waiting]
        current = innings.get("last_bowler")
        unused = {
            name for name in (innings.get("bowler_rotation") or [])
            if not innings["bowlers"].get(name, {}).get("balls") and name != current
        }
        return [(slot, name) for slot, name in enumerate(names) if name in unused]

    def control_impact(self, callback_id: str, action: str, game: dict, user_id: int) -> None:
        side = next((s for s in ("home", "away") if game["captains"].get(s) == user_id), None)
        if side is None:
            self.answer_callback(callback_id, "Only a team captain can use the Impact Player.")
            return
        used = game.setdefault("impact_used", {})
        if action == "back":
            self.answer_callback(callback_id)
            self.render_scorecard(game)
            return
        if used.get(side):
            self.answer_callback(callback_id, "Your team has already used its Impact Player.")
            return
        roster = TEAMS[game["teams"][side]]["players"]
        lineup = game["lineups"][side]
        bench = sorted((i for i in range(len(roster)) if i not in lineup), key=lambda i: roster[i])
        if not bench:
            self.answer_callback(callback_id, "Your squad has no one left on the bench.")
            return
        parts = action.split(":")
        if action == "open":
            self.answer_callback(callback_id)
            buttons = [
                self.button(f"{short_name(roster[i], 16)} ⭐{max(bat_rating(roster[i]), bowl_rating(roster[i]))}", f"ip:in:{i}")
                for i in bench
            ]
            rows = [buttons[k:k + 2] for k in range(0, len(buttons), 2)]
            rows.append([self.button("⬅️ Back to the match", "ip:back")])
            self.edit(
                game,
                "🔄 <b>IMPACT PLAYER</b>\n" + GOLD + "\nOne substitute per team. Choose who <b>comes in</b>:",
                rows, parse_mode="HTML",
            )
            return
        if parts[0] == "in" and len(parts) == 2:
            incoming = int(parts[1])
            candidates = self.impact_candidates(game, side)
            if incoming not in bench or not candidates:
                self.answer_callback(callback_id, "No one can be replaced right now — everyone has played.")
                return
            self.answer_callback(callback_id)
            buttons = [self.button(short_name(name, 18), f"ip:out:{incoming}:{slot}") for slot, name in candidates]
            rows = [buttons[k:k + 2] for k in range(0, len(buttons), 2)]
            rows.append([self.button("⬅️ Back to the match", "ip:back")])
            self.edit(
                game,
                f"🔄 <b>IMPACT PLAYER</b>\n{GOLD}\n<b>{esc(roster[incoming])}</b> comes in. Who <b>goes out</b>?\n"
                "<i>Only players who haven't batted or bowled yet can be replaced.</i>",
                rows, parse_mode="HTML",
            )
            return
        if parts[0] == "out" and len(parts) == 3:
            incoming, slot = int(parts[1]), int(parts[2])
            candidates = dict(self.impact_candidates(game, side))
            if incoming not in bench or slot not in candidates:
                self.answer_callback(callback_id, "That swap is no longer possible.")
                return
            outgoing = candidates[slot]
            incoming_name = roster[incoming]
            innings = game["innings"]
            lineup[slot] = incoming
            if side == game["batting_side"]:
                for batter in innings["batters"]:
                    if batter["name"] == outgoing and not batter["balls"] and not batter["out"]:
                        batter["name"] = incoming_name
            else:
                rotation = innings.get("bowler_rotation") or []
                for position, name in enumerate(rotation):
                    if name == outgoing:
                        rotation[position] = incoming_name
            used[side] = True
            game.setdefault("impact", {})[side] = {"in": incoming_name, "out": outgoing}
            innings["milestone_alert"] = [f"Impact Player: {incoming_name} replaces {outgoing}"]
            self.answer_callback(callback_id)
            self.render_scorecard(game)
            return
        self.answer_callback(callback_id, "Unknown option.")

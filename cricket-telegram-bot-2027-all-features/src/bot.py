"""Telegram Bot API client (standard library only) with full match lobby,
50-over support, BBL/IPL/INT 2027 squads, dynamic over-message replacement,
SQLite persistence, webhook cleanup, long-polling, and /health HTTP server for Render."""

from __future__ import annotations

import json
import os
import sqlite3
import ssl
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from src.game import (
    ALLOWED_OVERS,
    ALLOWED_PITCHES,
    BATTING_STYLES,
    BOWLING_STYLES,
    MatchState,
)
from src.teams import get_league_teams

_STATE_LOCK = threading.Lock()
ACTIVE_MATCHES: dict[int, MatchState] = {}
PENDING_LOBBIES: dict[int, dict[str, Any]] = {}
DB_PATH = os.getenv("BOT_DB_PATH", "bot_state.sqlite3")


def _init_db(db_path: str = DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leaderboard (
                chat_id INTEGER NOT NULL,
                team_name TEXT NOT NULL,
                wins INTEGER NOT NULL DEFAULT 0,
                losses INTEGER NOT NULL DEFAULT 0,
                ties INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (chat_id, team_name)
            )
            """
        )
        conn.commit()


def record_match_result(match: MatchState, db_path: str = DB_PATH) -> None:
    if not match.finished or not match.winner:
        return
    _init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        if match.winner == "Tie":
            for team in (match.home_team, match.away_team):
                conn.execute(
                    """
                    INSERT INTO leaderboard (chat_id, team_name, wins, losses, ties)
                    VALUES (?, ?, 0, 0, 1)
                    ON CONFLICT(chat_id, team_name) DO UPDATE SET ties = ties + 1
                    """,
                    (match.chat_id, team),
                )
        else:
            loser = match.away_team if match.winner == match.home_team else match.home_team
            conn.execute(
                """
                INSERT INTO leaderboard (chat_id, team_name, wins, losses, ties)
                VALUES (?, ?, 1, 0, 0)
                ON CONFLICT(chat_id, team_name) DO UPDATE SET wins = wins + 1
                """,
                (match.chat_id, match.winner),
            )
            conn.execute(
                """
                INSERT INTO leaderboard (chat_id, team_name, wins, losses, ties)
                VALUES (?, ?, 0, 1, 0)
                ON CONFLICT(chat_id, team_name) DO UPDATE SET losses = losses + 1
                """,
                (match.chat_id, loser),
            )
        conn.commit()


def get_leaderboard_text(chat_id: int, db_path: str = DB_PATH) -> str:
    _init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT team_name, wins, losses, ties
            FROM leaderboard
            WHERE chat_id = ?
            ORDER BY wins DESC, ties DESC, team_name ASC
            LIMIT 10
            """,
            (chat_id,),
        ).fetchall()
    if not rows:
        return "No completed matches recorded for this chat yet."
    lines = ["<b>Leaderboard (Top Teams)</b>"]
    for idx, (team, wins, losses, ties) in enumerate(rows, start=1):
        lines.append(f"{idx}. {team} — {wins}W / {losses}L / {ties}T")
    return "\n".join(lines)


def replace_scorecard_message(
    tg_client: Any,
    chat_id: int,
    prev_msg_id: int | None,
    html_text: str,
    reply_markup: dict | None = None,
) -> int:
    """Delete previous bot scorecard message and send a fresh one."""
    if prev_msg_id is not None:
        try:
            tg_client.call("deleteMessage", {"chat_id": chat_id, "message_id": prev_msg_id})
        except Exception:
            pass

    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": html_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    sent = tg_client.call("sendMessage", payload)
    return sent["result"]["message_id"]


def update_match_scorecard(
    tg_client: Any,
    match: MatchState,
    over_completed: bool,
    reply_markup: dict | None = None,
) -> int:
    """Replace message at each over completion (or initial send); edit in place mid-over."""
    html_text = match.render_scorecard(use_custom_emoji=True)
    if over_completed or match.scorecard_message_id is None:
        match.scorecard_message_id = replace_scorecard_message(
            tg_client,
            match.chat_id,
            match.scorecard_message_id,
            html_text,
            reply_markup=reply_markup,
        )
        return match.scorecard_message_id

    payload: dict[str, Any] = {
        "chat_id": match.chat_id,
        "message_id": match.scorecard_message_id,
        "text": html_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    try:
        tg_client.call("editMessageText", payload)
    except Exception:
        match.scorecard_message_id = replace_scorecard_message(
            tg_client,
            match.chat_id,
            match.scorecard_message_id,
            html_text,
            reply_markup=reply_markup,
        )
    return match.scorecard_message_id


class TelegramClient:
    def __init__(self, token: str, verify_ssl: bool = True) -> None:
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.ssl_context = None if verify_ssl else ssl._create_unverified_context()

    def call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/{method}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, context=self.ssl_context, timeout=35) as resp:
            return json.loads(resp.read().decode("utf-8"))


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, format: str, *args: Any) -> None:
        return


def _start_health_server() -> None:
    port = int(os.getenv("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Health server listening on port {port}", flush=True)


def _match_controls_markup(match: MatchState) -> dict[str, Any]:
    if match.finished:
        return {
            "inline_keyboard": [
                [{"text": "New Vs Bot Match", "callback_data": f"rematch:{match.league}"}],
            ]
        }
    return {
        "inline_keyboard": [
            [
                {"text": "Bowl 1 Ball", "callback_data": "bowl:1"},
                {"text": "Bowl Over", "callback_data": "bowl:over"},
            ],
            [
                {"text": "Style: Aggressive", "callback_data": "style:Aggressive"},
                {"text": "Style: Rotate", "callback_data": "style:Rotate strike"},
            ],
            [
                {"text": "Refresh", "callback_data": "refresh"},
                {"text": "Cancel", "callback_data": "cancel"},
            ],
        ]
    }


def _team_picker_markup(league: str, mode: str) -> dict[str, Any]:
    teams = list(get_league_teams(league).keys())
    rows: list[list[dict[str, str]]] = []
    for i in range(0, len(teams), 2):
        row = []
        for name in teams[i : i + 2]:
            short = name[:24]
            row.append({"text": name, "callback_data": f"pick:{mode}:{league}:{short}"})
        rows.append(row)
    return {"inline_keyboard": rows}


def _overs_picker_markup() -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": f"{o} Ov", "callback_data": f"overs:{o}"} for o in ALLOWED_OVERS],
        ]
    }


def _pitch_picker_markup() -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": p.title(), "callback_data": f"pitch:{p}"} for p in ALLOWED_PITCHES[:2]],
            [{"text": p.title(), "callback_data": f"pitch:{p}"} for p in ALLOWED_PITCHES[2:]],
        ]
    }


def _start_lobby(client: TelegramClient, chat_id: int, user_id: int, league: str, mode: str) -> None:
    with _STATE_LOCK:
        PENDING_LOBBIES[chat_id] = {
            "host_id": user_id,
            "league": league,
            "mode": mode,
            "home_team": None,
            "away_team": None,
            "overs": 20 if league != "int" else 50,
            "pitch": "balanced",
        }
    label = {"int": "International 2027", "ipl": "IPL 2027", "bbl": "BBL 2026-27"}[league]
    client.call(
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": f"<b>Select Home Team ({label})</b>",
            "parse_mode": "HTML",
            "reply_markup": _team_picker_markup(league, mode),
        },
    )


def _finalize_match(client: TelegramClient, chat_id: int, lobby: dict[str, Any]) -> None:
    league = lobby["league"]
    teams_map = get_league_teams(league)
    team_names = list(teams_map.keys())
    home_team = lobby["home_team"] or team_names[0]
    away_team = lobby["away_team"]
    if not away_team or away_team == home_team:
        away_team = next((t for t in team_names if t != home_team), team_names[0])

    home_xi = [p["name"] for p in teams_map[home_team]]
    away_xi = [p["name"] for p in teams_map[away_team]]

    match = MatchState(
        chat_id=chat_id,
        league=league,
        home_team=home_team,
        away_team=away_team,
        home_xi=home_xi,
        away_xi=away_xi,
        total_overs=int(lobby["overs"]),
        pitch=str(lobby["pitch"]),
    )
    with _STATE_LOCK:
        ACTIVE_MATCHES[chat_id] = match
        PENDING_LOBBIES.pop(chat_id, None)

    update_match_scorecard(client, match, over_completed=True, reply_markup=_match_controls_markup(match))


def _finish_check_and_record(match: MatchState) -> None:
    if match.finished:
        try:
            record_match_result(match)
        except Exception:
            pass


def _handle_callback(client: TelegramClient, callback: dict[str, Any]) -> None:
    cb_id = callback["id"]
    data = callback.get("data") or ""
    msg = callback.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return

    try:
        client.call("answerCallbackQuery", {"callback_query_id": cb_id})
    except Exception:
        pass

    if data.startswith("rematch:"):
        league = data.split(":", 1)[1]
        user_id = (callback.get("from") or {}).get("id", 0)
        _start_lobby(client, chat_id, user_id, league, "vsbot")
        return

    if data.startswith("pick:"):
        _, mode, league, team_prefix = data.split(":", 3)
        teams_map = get_league_teams(league)
        matched = next((t for t in teams_map if t.startswith(team_prefix)), next(iter(teams_map)))
        with _STATE_LOCK:
            lobby = PENDING_LOBBIES.get(chat_id)
            if not lobby:
                return
            if lobby["home_team"] is None:
                lobby["home_team"] = matched
                if mode == "vsbot":
                    lobby["away_team"] = next((t for t in teams_map if t != matched), matched)
                    client.call(
                        "sendMessage",
                        {
                            "chat_id": chat_id,
                            "text": f"<b>{matched}</b> vs Bot. Choose overs:",
                            "parse_mode": "HTML",
                            "reply_markup": _overs_picker_markup(),
                        },
                    )
                    return
                client.call(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": f"Home: <b>{matched}</b>. Select Away Team:",
                        "parse_mode": "HTML",
                        "reply_markup": _team_picker_markup(league, mode),
                    },
                )
                return
            lobby["away_team"] = matched
        client.call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": f"<b>{lobby['home_team']}</b> vs <b>{matched}</b>. Choose overs:",
                "parse_mode": "HTML",
                "reply_markup": _overs_picker_markup(),
            },
        )
        return

    if data.startswith("overs:"):
        overs = int(data.split(":", 1)[1])
        with _STATE_LOCK:
            lobby = PENDING_LOBBIES.get(chat_id)
            if not lobby:
                return
            lobby["overs"] = overs
        client.call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": f"Overs: <b>{overs}</b>. Choose pitch:",
                "parse_mode": "HTML",
                "reply_markup": _pitch_picker_markup(),
            },
        )
        return

    if data.startswith("pitch:"):
        pitch = data.split(":", 1)[1]
        with _STATE_LOCK:
            lobby = PENDING_LOBBIES.get(chat_id)
            if not lobby:
                return
            lobby["pitch"] = pitch
        _finalize_match(client, chat_id, lobby)
        return

    with _STATE_LOCK:
        match = ACTIVE_MATCHES.get(chat_id)
    if not match:
        return

    if data == "refresh":
        update_match_scorecard(client, match, over_completed=True, reply_markup=_match_controls_markup(match))
    elif data == "cancel":
        with _STATE_LOCK:
            ACTIVE_MATCHES.pop(chat_id, None)
        if match.scorecard_message_id is not None:
            try:
                client.call("deleteMessage", {"chat_id": chat_id, "message_id": match.scorecard_message_id})
            except Exception:
                pass
        client.call("sendMessage", {"chat_id": chat_id, "text": "Match cancelled."})
    elif data.startswith("style:"):
        style = data.split(":", 1)[1]
        if style in BATTING_STYLES and not match.finished:
            res = match.bowl_ball(batting_style=style, bowling_style=BOWLING_STYLES[2])
            _finish_check_and_record(match)
            update_match_scorecard(
                client,
                match,
                over_completed=res["over_completed"] or res["finished"],
                reply_markup=_match_controls_markup(match),
            )
    elif data.startswith("bowl:"):
        mode = data.split(":", 1)[1]
        if match.finished:
            return
        over_done = False
        if mode == "over":
            for _ in range(6):
                if match.finished:
                    break
                res = match.bowl_ball()
                over_done = res["over_completed"] or res["finished"]
                if over_done:
                    break
        else:
            res = match.bowl_ball()
            over_done = res["over_completed"] or res["finished"]
        _finish_check_and_record(match)
        update_match_scorecard(client, match, over_completed=over_done, reply_markup=_match_controls_markup(match))


def _handle_update(client: TelegramClient, update: dict[str, Any]) -> None:
    if "callback_query" in update:
        _handle_callback(client, update["callback_query"])
        return

    message = update.get("message")
    if not message:
        return
    chat_id = message["chat"]["id"]
    user_id = (message.get("from") or {}).get("id", 0)
    text = (message.get("text") or "").strip()
    cmd = text.split()[0].split("@")[0].lower() if text else ""

    if cmd == "/ping":
        client.call("sendMessage", {"chat_id": chat_id, "text": "Pong! Bot is online."})
    elif cmd in ("/start", "/help"):
        help_text = "\n".join([
            "<b>Cricket Simulator Bot (2027 Edition)</b>",
            "• /playint, /playipl, /playbbl (Group)",
            "• /vsbot, /vsbotipl, /vsbotbbl (Solo)",
            "• /leaderboard — Top teams in this chat",
            "• /refresh, /cancel — Scorecard controls",
            "• Overs: 2, 5, 10, 20, 50 | Dynamic over scorecard",
        ])
        client.call("sendMessage", {"chat_id": chat_id, "text": help_text, "parse_mode": "HTML"})
    elif cmd == "/leaderboard":
        client.call("sendMessage", {"chat_id": chat_id, "text": get_leaderboard_text(chat_id), "parse_mode": "HTML"})
    elif cmd == "/playint":
        _start_lobby(client, chat_id, user_id, "int", "group")
    elif cmd == "/playipl":
        _start_lobby(client, chat_id, user_id, "ipl", "group")
    elif cmd == "/playbbl":
        _start_lobby(client, chat_id, user_id, "bbl", "group")
    elif cmd == "/vsbot":
        _start_lobby(client, chat_id, user_id, "int", "vsbot")
    elif cmd == "/vsbotipl":
        _start_lobby(client, chat_id, user_id, "ipl", "vsbot")
    elif cmd == "/vsbotbbl":
        _start_lobby(client, chat_id, user_id, "bbl", "vsbot")
    elif cmd == "/refresh":
        with _STATE_LOCK:
            match = ACTIVE_MATCHES.get(chat_id)
        if match:
            update_match_scorecard(client, match, over_completed=True, reply_markup=_match_controls_markup(match))
    elif cmd == "/cancel":
        with _STATE_LOCK:
            match = ACTIVE_MATCHES.pop(chat_id, None)
            PENDING_LOBBIES.pop(chat_id, None)
        if match and match.scorecard_message_id is not None:
            try:
                client.call("deleteMessage", {"chat_id": chat_id, "message_id": match.scorecard_message_id})
            except Exception:
                pass
        client.call("sendMessage", {"chat_id": chat_id, "text": "Match cancelled."})


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN environment variable is required.")
    verify_ssl = os.getenv("TELEGRAM_SSL_VERIFY", "true").lower() != "false"
    _init_db()
    client = TelegramClient(token=token, verify_ssl=verify_ssl)

    me = client.call("getMe", {})
    print(f"Cricket Bot online as @{me['result']['username']}", flush=True)

    try:
        client.call("deleteWebhook", {"drop_pending_updates": False})
    except Exception as exc:
        print(f"Webhook cleanup skipped: {exc}", flush=True)

    _start_health_server()

    offset = 0
    conflict_delay = 15
    while True:
        try:
            updates = client.call("getUpdates", {"offset": offset, "timeout": 25})
            conflict_delay = 15
            for update in updates.get("result", []):
                offset = update["update_id"] + 1
                _handle_update(client, update)
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                print(f"Polling conflict (409); backing off {conflict_delay}s.", flush=True)
                time.sleep(conflict_delay)
                conflict_delay = min(conflict_delay * 2, 120)
            else:
                print(f"Polling HTTP error: {exc}", flush=True)
                time.sleep(3)
        except Exception as exc:
            print(f"Polling error: {exc}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()

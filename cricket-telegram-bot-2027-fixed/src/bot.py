"""Telegram Bot API client (standard library only) with dynamic over-message replacement,
long-polling loop, webhook cleanup, and /health HTTP server for Render."""

from __future__ import annotations

import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from src.game import MatchState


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
            # Ignore already-deleted or expired messages so gameplay never stalls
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

    tg_client.call("editMessageText", payload)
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
        # Suppress noisy health-check access logs
        return


def _start_health_server() -> None:
    port = int(os.getenv("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"Health server listening on port {port}", flush=True)


def _handle_update(client: TelegramClient, update: dict[str, Any]) -> None:
    message = update.get("message")
    if not message:
        return
    chat_id = message["chat"]["id"]
    text = (message.get("text") or "").strip()

    if text.startswith("/ping"):
        client.call("sendMessage", {"chat_id": chat_id, "text": "Pong! Bot is online."})
    elif text.startswith("/start") or text.startswith("/help"):
        help_text = (
            "<b>Cricket Simulator Bot (2027 Edition)</b>\n"
            "Commands:\n"
            "/playint - International match\n"
            "/playipl - IPL 2027 match\n"
            "/playbbl - BBL 2026-27 match\n"
            "/vsbot - Vs Bot (International)\n"
            "/vsbotipl - Vs Bot (IPL 2027)\n"
            "/vsbotbbl - Vs Bot (BBL 2026-27)\n"
            "/ping - Check bot status"
        )
        client.call(
            "sendMessage",
            {"chat_id": chat_id, "text": help_text, "parse_mode": "HTML"},
        )


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN environment variable is required.")
    verify_ssl = os.getenv("TELEGRAM_SSL_VERIFY", "true").lower() != "false"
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
                print(
                    f"Polling conflict (409); backing off {conflict_delay}s.",
                    flush=True,
                )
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

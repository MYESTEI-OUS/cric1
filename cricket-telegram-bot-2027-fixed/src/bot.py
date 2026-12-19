"""Telegram Bot API client (standard library only) with dynamic over-message replacement."""

from __future__ import annotations

import json
import os
import ssl
import urllib.request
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
        with urllib.request.urlopen(req, context=self.ssl_context, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN environment variable is required.")
    verify_ssl = os.getenv("TELEGRAM_SSL_VERIFY", "true").lower() != "false"
    client = TelegramClient(token=token, verify_ssl=verify_ssl)
    me = client.call("getMe", {})
    print(f"Cricket Bot online as @{me['result']['username']}")


if __name__ == "__main__":
    main()

"""Telegram premium (custom) emoji support.

Since Bot API 9.4 a bot can show custom emoji in messages it sends to private chats,
groups and supergroups when the bot's OWNER has Telegram Premium (or when the bot has
bought extra usernames on Fragment). Custom emoji can also appear on inline buttons.

How it works here: you give the bot a map of normal emoji -> custom emoji ID, and every
matching emoji in the bot's messages and button labels is upgraded automatically. With no
map, or if Telegram refuses a request, the bot quietly falls back to normal emoji.

Set the map with the CUSTOM_EMOJI_MAP environment variable (a JSON object) or a
`custom_emoji.json` file. Use the /emojiid command to read the IDs of premium emoji.
"""

from __future__ import annotations

import copy
import json
import os
import re
import sys
from pathlib import Path

VS16 = "\ufe0f"
METHODS = {"sendMessage", "editMessageText"}
_PROTECTED = re.compile(r"(<(code|pre)\b.*?</\2>)", re.DOTALL | re.IGNORECASE)
_TAG = re.compile(r"(<[^>]*>)")
_ERROR_HINTS = ("emoji", "entit", "icon", "document_invalid", "button_")


def _normalise_key(key: str) -> str:
    return key.replace(VS16, "")


class CustomEmoji:
    def __init__(self, mapping: dict | None = None):
        self.mapping: dict[str, str] = {}
        for key, value in (mapping or {}).items():
            emoji_id = str(value).strip()
            plain = _normalise_key(str(key)).strip()
            if plain and emoji_id.isdigit():
                self.mapping[plain] = emoji_id
        self.enabled = bool(self.mapping)
        self._pattern = (
            re.compile("(" + "|".join(re.escape(key) for key in sorted(self.mapping, key=len, reverse=True)) + ")" + VS16 + "?")
            if self.mapping else None
        )

    @classmethod
    def from_environment(cls) -> "CustomEmoji":
        raw = os.environ.get("CUSTOM_EMOJI_MAP", "").strip()
        if not raw:
            path = Path(os.environ.get("CUSTOM_EMOJI_FILE", "custom_emoji.json"))
            if path.is_file():
                raw = path.read_text(encoding="utf-8")
        if not raw:
            return cls()
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("expected a JSON object")
        except ValueError as error:
            print(f"Ignoring the custom emoji map: {error}", file=sys.stderr)
            return cls()
        return cls(data)

    # ------------------------------------------------------------------ decorating
    def _decorate_plain(self, text: str) -> str:
        pieces = _TAG.split(text)
        for number in range(0, len(pieces), 2):  # even items are text, odd items are HTML tags
            pieces[number] = self._pattern.sub(
                lambda m: f'<tg-emoji emoji-id="{self.mapping[m.group(1)]}">{m.group(0)}</tg-emoji>',
                pieces[number],
            )
        return "".join(pieces)

    def decorate_text(self, text: str) -> str:
        """Wrap mapped emoji in <tg-emoji> tags (HTML parse mode), skipping code blocks."""
        if not self._pattern or not text:
            return text
        out: list[str] = []
        position = 0
        for block in _PROTECTED.finditer(text):
            out.append(self._decorate_plain(text[position:block.start()]))
            out.append(block.group(0))  # a <code>/<pre> block, left untouched
            position = block.end()
        out.append(self._decorate_plain(text[position:]))
        return "".join(out)

    def decorate_button(self, button: dict) -> dict:
        text = button.get("text", "")
        if not self._pattern or not text:
            return button
        for key in sorted(self.mapping, key=len, reverse=True):
            if text.startswith(key):
                rest = text[len(key):].lstrip(VS16).lstrip()
                return {**button, "text": rest or key, "icon_custom_emoji_id": self.mapping[key]}
        return button

    def decorate(self, method: str, parameters: dict) -> dict:
        """Return a decorated copy of the request (the original is never changed)."""
        if not self.enabled or method not in METHODS:
            return parameters
        result = copy.deepcopy(parameters)
        if result.get("parse_mode") == "HTML" and isinstance(result.get("text"), str):
            result["text"] = self.decorate_text(result["text"])
        markup = result.get("reply_markup")
        if isinstance(markup, dict) and markup.get("inline_keyboard"):
            markup["inline_keyboard"] = [
                [self.decorate_button(button) for button in row] for row in markup["inline_keyboard"]
            ]
        return result

    # ------------------------------------------------------------------ safety net
    @staticmethod
    def looks_like_emoji_error(error: Exception) -> bool:
        text = str(error).casefold()
        return any(hint in text for hint in _ERROR_HINTS)

    def disable(self, reason: str) -> None:
        print(f"Custom emoji turned off because Telegram refused them: {reason}", file=sys.stderr)
        self.enabled = False


def extract_custom_emoji(message: dict) -> list[tuple[str, str]]:
    """(fallback emoji, custom emoji ID) pairs found in a message, in order."""
    text = message.get("text") or message.get("caption") or ""
    entities = message.get("entities") or message.get("caption_entities") or []
    raw = text.encode("utf-16-le")
    found: list[tuple[str, str]] = []
    for entity in entities:
        if entity.get("type") != "custom_emoji" or not entity.get("custom_emoji_id"):
            continue
        start, length = entity["offset"] * 2, entity["length"] * 2
        fallback = raw[start:start + length].decode("utf-16-le", errors="ignore")
        found.append((fallback, str(entity["custom_emoji_id"])))
    return found

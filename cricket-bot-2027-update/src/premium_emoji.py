"""Telegram premium (custom) emoji support.

Since Bot API 9.4 a bot may show custom emoji in the messages it sends (and on
inline-keyboard buttons) when the *bot owner* has Telegram Premium, or when the
bot has bought extra usernames on Fragment.

How it works here: every normal emoji the bot already writes (🏏, 🔥, 🏆 ...) can
be mapped to a custom emoji id. `PremiumEmoji.apply()` rewrites HTML messages so
each mapped emoji becomes <tg-emoji emoji-id="...">🏏</tg-emoji>, and
`PremiumEmoji.decorate_keyboard()` moves a button's leading emoji into
`icon_custom_emoji_id`. The plain emoji stays as the fallback, so clients (and
non-premium forwards) that cannot show custom emoji still see the normal one.

The mapping is stored in the database (see `TelegramBot.load_premium_emoji`) and
managed by the admin with the /premium command.
"""

from __future__ import annotations

import copy
import json
import re

VS16 = "\ufe0f"  # emoji variation selector


def _base(emoji: str) -> str:
    return emoji.replace(VS16, "")


class PremiumEmoji:
    def __init__(self, mapping: dict[str, str] | None = None, enabled: bool = True):
        self.enabled = enabled
        self.failures = 0
        self.map: dict[str, str] = {}
        self._pattern: re.Pattern | None = None
        self.update(mapping or {})

    # ------------------------------------------------------------------ mapping
    def update(self, mapping: dict[str, str]) -> int:
        added = 0
        for emoji, emoji_id in mapping.items():
            emoji, emoji_id = _base(str(emoji)).strip(), str(emoji_id).strip()
            if emoji and emoji_id.isdigit():
                self.map[emoji] = emoji_id
                added += 1
        self._pattern = None
        return added

    def clear(self) -> None:
        self.map.clear()
        self._pattern = None

    def __bool__(self) -> bool:
        return self.enabled and bool(self.map)

    def to_json(self) -> str:
        return json.dumps({"enabled": self.enabled, "map": self.map}, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str | None) -> "PremiumEmoji":
        try:
            data = json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        mapping = data.get("map") if isinstance(data.get("map"), dict) else data
        return cls(
            {k: v for k, v in mapping.items() if isinstance(k, str)} if mapping else {},
            enabled=bool(data.get("enabled", True)) if "enabled" in data else True,
        )

    @property
    def pattern(self) -> re.Pattern | None:
        if self._pattern is None and self.map:
            keys = sorted(self.map, key=len, reverse=True)
            self._pattern = re.compile("(" + "|".join(re.escape(key) for key in keys) + f")({VS16})?")
        return self._pattern

    # ------------------------------------------------------------------ messages
    def apply(self, html_text: str) -> str:
        """Wrap every mapped emoji in an HTML message with <tg-emoji>."""
        pattern = self.pattern
        if not self or pattern is None or not html_text:
            return html_text
        pieces = re.split(r"(<[^>]*>)", html_text)
        protected = 0  # inside <code>/<pre>/<tg-emoji>, where custom emoji are not allowed
        out = []
        for piece in pieces:
            if piece.startswith("<") and piece.endswith(">"):
                tag = piece.strip("<>/ ").split()[0].lower() if piece.strip("<>/ ") else ""
                if tag in ("code", "pre", "tg-emoji"):
                    protected += -1 if piece.startswith("</") else 1
                    protected = max(0, protected)
                out.append(piece)
            elif protected:
                out.append(piece)
            else:
                out.append(pattern.sub(
                    lambda m: f'<tg-emoji emoji-id="{self.map[m.group(1)]}">{m.group(0)}</tg-emoji>',
                    piece,
                ))
        return "".join(out)

    # ------------------------------------------------------------------ buttons
    def decorate_button(self, button: dict) -> dict:
        """Move a button's leading emoji into icon_custom_emoji_id (if it is mapped)."""
        pattern = self.pattern
        text = button.get("text", "")
        if not self or pattern is None or "icon_custom_emoji_id" in button:
            return button
        match = pattern.match(text)
        if not match or not text[match.end():].strip():
            return button
        decorated = dict(button)
        decorated["icon_custom_emoji_id"] = self.map[match.group(1)]
        decorated["text"] = text[match.end():].lstrip()
        return decorated

    def decorate_markup(self, markup):
        if not self or not isinstance(markup, dict) or "inline_keyboard" not in markup:
            return markup
        return {
            **markup,
            "inline_keyboard": [
                [self.decorate_button(button) for button in row] for row in markup["inline_keyboard"]
            ],
        }

    # ------------------------------------------------------------------ requests
    TEXT_FIELD = {"sendMessage": "text", "editMessageText": "text"}

    def decorate_request(self, method: str, parameters: dict | None) -> dict | None:
        """Return a premium-emoji version of an API request, or None if nothing changes."""
        if not self or not parameters:
            return None
        changed = False
        result = copy.copy(parameters)
        field = self.TEXT_FIELD.get(method)
        if field and parameters.get("parse_mode") == "HTML" and isinstance(parameters.get(field), str):
            new_text = self.apply(parameters[field])
            if new_text != parameters[field]:
                result[field] = new_text
                changed = True
        if method in ("sendMessage", "editMessageText", "editMessageReplyMarkup") and parameters.get("reply_markup"):
            new_markup = self.decorate_markup(parameters["reply_markup"])
            if new_markup != parameters["reply_markup"]:
                result["reply_markup"] = new_markup
                changed = True
        return result if changed else None


def custom_emoji_from_message(message: dict) -> dict[str, str]:
    """Read {fallback emoji: custom_emoji_id} from a Telegram message's entities."""
    found: dict[str, str] = {}
    for key in ("text", "caption"):
        text = message.get(key)
        if not text:
            continue
        entities = message.get("entities" if key == "text" else "caption_entities") or []
        raw = text.encode("utf-16-le")
        for entity in entities:
            if entity.get("type") != "custom_emoji" or not entity.get("custom_emoji_id"):
                continue
            start, length = entity["offset"] * 2, entity["length"] * 2
            emoji = raw[start:start + length].decode("utf-16-le", errors="ignore")
            if emoji:
                found[_base(emoji)] = entity["custom_emoji_id"]
    return found


def is_emoji_error(error: Exception) -> bool:
    text = str(error).casefold()
    return "emoji" in text or "entities" in text or "entity" in text

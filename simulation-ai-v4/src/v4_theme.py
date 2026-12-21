from dataclasses import dataclass

@dataclass(frozen=True)
class V4Theme:
    name: str = "black_gold"
    brand_title: str = "SIMULATION AI · V4"
    header_rule: str = "━━━━━━━━━━━━━━━━━━━━"
    accent_bar: str = "🥇"

TEAM_LOGOS = {
    "PHON": "🏏",
    "WHOT": "⚡",
}

PREMIUM_SCORE_EMOJI = {
    "dot": ("⚪", None),
    "1": ("➊", None),
    "2": ("➋", None),
    "4": ("💥 4️⃣", None),
    "6": ("🚀 6️⃣", None),
    "W": ("💀 🏏", None),
    "WD": ("🚨", None),
    "NB": ("🚨", None),
}

def team_badge(code: str) -> str:
    key = (code or "").upper()
    logo = TEAM_LOGOS.get(key, "🛡️")
    return f"{logo} {key}" if key else logo

def format_ball_token(outcome: str, use_premium: bool = True) -> str:
    token = str(outcome).upper()
    fallback, custom_id = PREMIUM_SCORE_EMOJI.get(token, (token, None))
    if use_premium and custom_id:
        return f'<tg-emoji emoji-id="{custom_id}">{fallback}</tg-emoji>'
    return fallback

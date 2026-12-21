from typing import Any, Dict, List, Optional
from src.v4_theme import V4Theme, team_badge, format_ball_token

try:
    from telegram.error import BadRequest
except Exception:
    class BadRequest(Exception):
        pass

THEME = V4Theme()

def render_live_scoreboard(match: Dict[str, Any], over_complete: bool = False) -> str:
    balls = [format_ball_token(b) for b in match.get("last_over_balls", [])]
    last_over_line = " ".join(balls) if balls else "—"
    commentary_lines: List[str] = match.get("latest_over_commentary", [])
    commentary_block = "\n".join(commentary_lines[-12:]) if commentary_lines else "Awaiting delivery..."

    bat_rows = "\n".join(
        f"{'💯 ' if b.get('runs', 0) >= 100 else '🔹 '}{b['name']}  {b['runs']}({b['balls']}) 4s:{b['fours']} 6s:{b['sixes']} SR:{b['sr']}"
        for b in match.get("batters", [])
    )
    bowl_rows = "\n".join(
        f"{b['name']} [{b.get('style','pace')}] {b['overs']}ov {b['runs']}R {b['wickets']}W Econ:{b['econ']} Left:{b['left']}"
        for b in match.get("bowlers", [])
    )

    status_tag = "✅ OVER COMPLETE — SELECT NEXT BOWLER" if over_complete else "⚡ LIVE IN-PLAY"
    p = match.get("partnership", {"runs": 0, "balls": 0, "bonus": "+0%"})

    return (
        f"{THEME.accent_bar} <b>{THEME.brand_title}</b> · <code>#{match.get('id','')}</code>\n"
        f"Innings {match.get('innings', 1)} · {match.get('phase', 'Middle')} · Pitch: {match.get('pitch', 'Hard')}\n"
        f"{team_badge(match.get('batting_team','PHON'))} <b>{match.get('runs',0)}/{match.get('wickets',0)}</b> "
        f"({match.get('overs','0.0')}/20) vs {team_badge(match.get('bowling_team','WHOT'))}\n"
        f"CRR: <b>{match.get('crr','0.00')}</b> · Proj: <b>{match.get('projected',0)}</b> · {status_tag}\n"
        f"{THEME.header_rule}\n"
        f"{bat_rows or 'No active batters'}\n"
        f"🤝 Partnership: {p['runs']} ({p['balls']}) · {p['bonus']}\n"
        f"Last Over: {last_over_line}\n"
        f"{THEME.header_rule}\n"
        f"<blockquote expandable>{bowl_rows or 'No bowlers'}</blockquote>\n"
        f"🎙 <b>Latest Over Commentary</b>\n{commentary_block}"
    )

async def sync_scoreboard_message(bot, chat_id: int, match: Dict[str, Any], reply_markup=None, over_complete: bool = False) -> int:
    text = render_live_scoreboard(match, over_complete=over_complete)
    msg_id: Optional[int] = match.get("scoreboard_message_id")

    if msg_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg_id,
                text=text,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
            return msg_id
        except BadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return msg_id

    sent = await bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML", reply_markup=reply_markup)
    match["scoreboard_message_id"] = sent.message_id
    return sent.message_id

async def clear_over_picker(bot, chat_id: int, match: Dict[str, Any]) -> None:
    picker_id: Optional[int] = match.get("over_picker_message_id")
    if not picker_id:
        return
    try:
        await bot.delete_message(chat_id=chat_id, message_id=picker_id)
    except BadRequest:
        pass
    finally:
        match["over_picker_message_id"] = None

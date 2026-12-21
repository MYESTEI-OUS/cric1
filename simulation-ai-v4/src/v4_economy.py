import time
from typing import Dict, Any, Tuple

DAY_SEC = 86400
HOUR_SEC = 3600

def build_home_dashboard(player: Dict[str, Any], now: float | None = None) -> str:
    now = time.time() if now is None else now
    last_daily = float(player.get("last_daily_at", 0.0))
    streak = int(player.get("streak_days", 0))
    reset_in = max(0, int((last_daily + 2 * DAY_SEC) - now)) if last_daily else 0
    reset_hrs = reset_in // HOUR_SEC

    return (
        f"🥇 <b>Welcome back, {player.get('display_name', 'Player')}!</b>\n"
        f"🏏 Team: <b>{player.get('team_name', 'Unregistered XI')}</b>\n"
        f"🪙 Coins: <b>{int(player.get('coins', 0)):,}</b>  |  💎 Gems: <b>{int(player.get('gems', 0)):,}</b>\n"
        f"👥 Squad: <b>{int(player.get('squad_count', 0))}</b>  |  "
        f"🏆 Record: <b>{int(player.get('wins', 0))}W / {int(player.get('losses', 0))}L</b>\n"
        f"🔥 Streak: <b>{streak} days</b> (~{reset_hrs}h to reset)\n"
        f"🎁 Ready: /daily · /claim · /gspin · Free Pack (Mini App)\n"
        f"All commands: /commands · Guide: /howto"
    )

def claim_daily_reward(player: Dict[str, Any], now: float | None = None) -> Tuple[bool, str]:
    now = time.time() if now is None else now
    last_daily = float(player.get("last_daily_at", 0.0))
    elapsed = now - last_daily if last_daily else DAY_SEC + 1

    if elapsed < DAY_SEC:
        rem = int(DAY_SEC - elapsed)
        return False, f"⏳ Daily already claimed. Next in {rem // HOUR_SEC}h {(rem % HOUR_SEC) // 60}m."

    if last_daily and elapsed <= 2 * DAY_SEC:
        player["streak_days"] = int(player.get("streak_days", 0)) + 1
    else:
        player["streak_days"] = 1

    bonus = 2500 + min(player["streak_days"], 30) * 250
    player["coins"] = int(player.get("coins", 0)) + bonus
    player["last_daily_at"] = now
    return True, f"📅 Claimed +{bonus:,} coins! 🔥 Streak: {player['streak_days']} days."

def claim_hourly_reward(player: Dict[str, Any], now: float | None = None) -> Tuple[bool, str]:
    now = time.time() if now is None else now
    last_hourly = float(player.get("last_hourly_at", 0.0))
    elapsed = now - last_hourly if last_hourly else HOUR_SEC + 1

    if elapsed < HOUR_SEC:
        rem = int(HOUR_SEC - elapsed)
        return False, f"⏰ Hourly cooldown: {rem // 60}m {rem % 60}s left."

    reward = 500
    player["coins"] = int(player.get("coins", 0)) + reward
    player["last_hourly_at"] = now
    return True, f"⏰ Claimed +{reward:,} coins!"

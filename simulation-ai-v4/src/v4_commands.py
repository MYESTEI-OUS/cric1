V4_COMMANDS = {
    "profile": "Complete player profile",
    "team": "View your cricket team",
    "squad": "View all owned players",
    "stats": "Career statistics",
    "record": "Wins, losses and trophies",
    "rank": "Your global rank",
    "inventory": "All owned items",
    "badges": "Achievements and badges",
    "balance": "Coins and gems",
    "daily": "Daily rewards",
    "claim": "Hourly rewards",
    "gspin": "Lucky card spin",
    "shop": "Player-card marketplace",
    "trade": "Trade player cards",
    "send": "Send coins to another player",
    "upgrade": "Upgrade player cards",
    "quests": "Daily and weekly missions",
    "redeem": "Redeem reward codes",
    "cards": "Browse player cards",
    "openpack": "Open a card pack",
    "collection": "View collection",
    "sell": "Sell duplicate cards",
    "exchange": "Exchange cards",
    "evolve": "Evolve eligible cards",
    "wishlist": "Save favourite players",
    "leaderboard": "Global leaderboard",
    "tournament": "Join tournaments",
    "challenge": "Challenge another player",
    "head2head": "Compare two players",
    "club": "Create or join a cricket club",
    "clubwar": "Club vs club competition",
    "season": "Current competitive season",
    "trophies": "View achievements",
    "commands": "Complete command list",
    "howto": "Beginner-friendly game guide",
}

def render_commands_list() -> str:
    lines = ["🥇 <b>Simulation AI V4 — Commands</b>"]
    for cmd, desc in V4_COMMANDS.items():
        lines.append(f"/{cmd} — {desc}")
    return "\n".join(lines)

def render_howto_guide() -> str:
    return (
        "🥇 <b>How to Play Simulation AI V4</b>\n"
        "1. Check your dashboard with /profile and balance with /balance.\n"
        "2. Claim /daily and /claim rewards to keep your login streak alive.\n"
        "3. Start or join a match — the toss is strictly 50/50 and locked once per match.\n"
        "4. Use the single live scoreboard to track innings, bowling types (pace, spin, swing, medium pace), and last-over commentary.\n"
        "5. Type /commands anytime for the full command list."
    )

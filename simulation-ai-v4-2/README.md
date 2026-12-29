# Cricket Simulator Telegram Bot

A Python Telegram bot for multiplayer and single-player cricket. In group multiplayer, two captains choose teams and XIs; in Vs Bot, one player chooses a team and XI while the bot selects an opponent and plays the other side. Both modes support international and IPL matches, overs and pitch selection, interactive player decisions, and a live scorecard.

## Set up the Telegram bot

1. In Telegram, message [@BotFather](https://t.me/BotFather), run `/newbot`, and follow its instructions.
2. Copy the token BotFather gives you.
3. Copy `.env.example` to `.env` and add your token after `TELEGRAM_BOT_TOKEN=`. Keep `.env` private.
4. If your environment uses a TLS inspection proxy or self-signed certificate, set `TELEGRAM_SSL_VERIFY=false` before starting the bot so Python will allow Telegram's HTTPS connection. Otherwise leave it unset for normal verification.
5. Install Python 3.10 or newer. This bot uses only Python's standard library, so no packages need installing.
6. From this folder, run:

   ```sh
   python3 -m unittest discover -s test -v
   python3 -m src.bot
   ```

7. Open your bot in Telegram and send `/start`.

## Play

- In a group, send `/playint` (international), `/playipl` (IPL 2027) or `/playbbl` (Big Bash 2026-27) for a multiplayer match. A second member joins as away captain.
- In a private chat, send `/vsbot` (international), `/vsbotipl` (IPL 2027) or `/vsbotbbl` (Big Bash). Choose your team and XI; the bot automatically selects the opponent and its XI.
- In either mode, the host/player chooses 2, 5, 10, 20 or 50 overs (ODI) and a pitch: balanced, batting paradise, green seamer, or turning track.
- The home team bats first. The batting captain chooses Aggressive, Defensive, Ultra aggressive, Hit gaps, or Rotate strike; the bowling captain then chooses Aggressive, Defensive, Variation, or Knuckle ball.
- The styled scorecard, batter figures, and bowling figures update after each ball, with run rates and chase details. The innings ends after the selected overs or 10 wickets; the away side chases the target.
- The bundled international and IPL franchise player squads are starter lists, not live/current team sheets. Active match state is saved locally in `bot_state.sqlite3` and restored when the bot restarts; keep this file with the bot if moving machines.
- Use `/cancel` to stop a match (host only), `/help` for a reminder, `/ping` to check that the bot is online, `/members` to display the group member count, and `/refresh` to redraw the active lobby or live match screen.

For always-on hosting, run the bot on a stable server or cloud VM, keep the token in a private `.env`, and restart it automatically if needed. The bot itself supports uptime checks and group member lookup for operational monitoring.

The bot needs an internet connection and a valid BotFather token to connect to Telegram.

## Deploy on Render's free plan

The Render Blueprint in `render.yaml` creates a free Python web service. On Render, the bot switches from long polling to Telegram webhooks and serves `/health` for service checks. Add `TELEGRAM_BOT_TOKEN` as a secret environment variable in Render; never commit `.env` or paste the token into chat.

Render's free web services can spin down after 15 minutes without inbound traffic and do not include persistent disks. Telegram webhook traffic can wake the service, but startup may delay replies, and match state stored in SQLite may be lost when the service restarts or redeploys. Use a paid background worker or another persistent host for reliable always-on play and saved matches.


## Player accounts and backups

Every user gets an account on first contact: a player ID (`SIM-000001`) and 5,000 starter coins, shown in `/profile`.

Because free hosting can wipe the SQLite file on every restart, players can save their account themselves:

- `/store` (private chat) sends a signed backup file with the player ID, coins and captain/spectator stats.
- Send the file back with the caption `/restore`, or reply to it with `/restore`, to load it.

Backups are signed with HMAC-SHA256, so edited files are rejected, and each carries a revision number, so an old backup cannot restore coins that were already spent. Set `BACKUP_SECRET` (the Render blueprint generates one) so backups stay valid if the bot token ever changes; changing it invalidates existing backups.

## Theme

The PNG scorecard uses the premium broadcast palette (deep blue, white and red).


## What's new (December 2026 update)

- **Squads:** all 10 IPL 2027 squads (after the 16 Dec 2026 auction) and all 8 BBL|16 (2026-27) squads. Roles and ratings are game values and can be edited in `src/squads.py`. International squads are unchanged. Squads change during a season, so treat them as a snapshot.
- **50-over matches:** pick "50 overs (ODI)" on the overs screen. Longer formats use scaled outcome weights so scores look like ODIs (about 290 on a balanced pitch). A bowler may bowl up to 10 overs.
- **One live scorecard:** after every over the bot sends the scorecard again at the bottom of the chat and deletes the previous one.
- **Clean chat:** ball-by-ball commentary and extra pop-up messages (milestone cheers, DRS notices) are hidden by default. The host can use `/commentary` and `/popups` to turn them on or off. Milestones and DRS results still show inside the scorecard.

## Premium (custom) emoji

Telegram lets bots show premium emoji when the **bot owner has Telegram Premium** (Bot API 9.4+). They work in messages and on button labels.

1. As the Premium owner, send the bot `/emojiid` followed by the premium emoji you want, for example `/emojiid 🏏🔥`.
2. The bot replies with a ready-to-paste JSON map.
3. In Render, add an environment variable `CUSTOM_EMOJI_MAP` with that JSON, for example `{"🏏": "1234567890123456789"}`, and redeploy.

Every normal emoji in the map is then upgraded automatically in all messages and buttons. Without a map, or if Telegram refuses a request, the bot falls back to normal emoji by itself.


## Simulation AI V4

V4 is an upgrade on top of V3: every V3 command and feature is still there.

**Live broadcast scoreboard (default).** One message holds the whole match: innings, phase (Powerplay / Middle / Death), pitch, match ID, score, CRR and projected total (or target and RRR when chasing), the two batters, the partnership with its scoring bonus, the bowler table, last-over symbols, plus tap-to-expand blocks for all bowlers (with overs left) and last-over commentary. It is edited after every ball. After every over it is sent again at the bottom of the chat and the previous one is deleted, along with any temporary picture. The match state lives in the database, so deleting or editing messages never loses anything. `/view` (or Manage match) switches back to the V3 "classic" scorecard.

Under the scoreboard: **Manage match** (sim mode, bowler mode, commentary, pop-ups, style), **View Match** (scorecard picture), **Impact Player** (one substitute per team: someone who has not batted or bowled yet is swapped for a bench player) and **Manage Batting** (choose who walks in next).

**Bowling types.** Every bowler is Pace ⚡, Spin 🌀, Swing 🎯 or Medium pace 🔥 (see `src/teams.py` to edit). The type changes the real outcome weights and depends on the pitch, the phase (swing in the powerplay, spin in the middle, pace and medium at the death) and the batter's approach (e.g. ultra-aggressive against spin). Settled partnerships add up to +5% scoring (+1% per 20 runs).

**Toss.** The host calls 👑 Heads or 🪙 Tails; the coin is a plain 50/50 `random.choice`, nothing influences it. The result is saved in the match state the moment it is made, so a restart or refresh can never re-toss. The winner chooses to bat or bowl.

**Rewards, gems and cards.**
- `/start` is a live dashboard (coins, gems, squad size, record, login streak, rewards ready) read from the database. New players get a 12-card starter squad.
- `/daily` grows with your login streak (+10 gems every 7th day), `/claim` pays every hour, `/gspin` is a Lucky Card Pick (keep one of three cards, once a day), `/openpack` has a Free Pack (every 12h), a Standard Pack (coins) and a Premium Pack (gems, Rare or better guaranteed).
- Cards come from the real squads and are Common, Rare, Epic or Legendary by rating. `/squad`, `/team`, `/setteam`, `/sell` (spare duplicates), `/send`, `/balance`, `/inventory`, `/record`, `/rank`, `/badges`, `/leaderboard`, `/commands`, `/howto`.
- Players are notified once a day (private chat) when rewards are ready.
- `/store` and `/restore` now also save gems, streaks, team name and the card collection.

**Theme.** Black + gold scorecard pictures by default. Set `SCORECARD_THEME=broadcast` for the V3 blue palette. Other options: `SCOREBOARD_STYLE=classic` to make the V3 scorecard the default and `TOSS_ANIMATION_SECONDS=0` to skip the coin-flip frame.

**Premium emoji.** Fill `CUSTOM_EMOJI_MAP` (see `custom_emoji.example.json` for the glyphs the bot uses, and use `/emojiid` to read IDs). Works when the bot owner has Telegram Premium.

Not built yet: the Telegram Mini App (the free pack is in the chat for now), marketplace/trading, upgrades/evolution, clubs, tournaments, challenges.

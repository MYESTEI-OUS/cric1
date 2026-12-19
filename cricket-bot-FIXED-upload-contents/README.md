# Cricket Simulator Telegram Bot

A Python Telegram bot for multiplayer and single-player cricket. In group multiplayer, two captains choose teams and XIs; in Vs Bot, one player chooses a team and XI while the bot selects an opponent and plays the other side. Both modes support international, IPL 2027 and Big Bash (BBL|16) matches, overs and pitch selection, interactive player decisions, and a live scorecard.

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

- In a group, send `/playint` for an international multiplayer match, `/playipl` for IPL 2027 or `/playbbl` for the Big Bash. A second member joins as away captain.
- In a private chat, send `/vsbot` for international cricket, `/vsbotipl` for IPL or `/vsbotbbl` for the Big Bash. Choose your team and XI; the bot automatically selects the opponent and its XI.
- In either mode, the host/player chooses 2, 5, 10, 20 or 50 overs (a one-day match) and a pitch: balanced, batting paradise, green seamer, or turning track.
- The home team bats first. The batting captain chooses Aggressive, Defensive, Ultra aggressive, Hit gaps, or Rotate strike; the bowling captain then chooses Aggressive, Defensive, Variation, or Knuckle ball.
- The styled scorecard, batter figures, and bowling figures update after each ball, with run rates and chase details. The innings ends after the selected overs or 10 wickets; the away side chases the target.
- The bundled squads are the IPL 2027 post-auction squads (as of 16 December 2026), the BBL|16 squads (as of December 2026) and a starter list for each international side. They are not live team sheets: edit `src/teams.py` when squads change. Active match state is saved locally in `bot_state.sqlite3` and restored when the bot restarts; keep this file with the bot if moving machines.
- By default the chat only shows the live scorecard. A fresh scorecard message is posted after every over and the previous one is deleted. The host can send `/chatty` to also show ball-by-ball commentary, sledging and milestone messages.
- Use `/daily` to claim 500 coins every 24 hours.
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


## Premium (custom) emoji

Telegram bots can show animated premium emoji since Bot API 9.4, **if the bot owner has Telegram Premium** (or the bot bought extra usernames on Fragment). The bot keeps working with normal emoji when this is not set up.

1. Set `ADMIN_USER_IDS` to your Telegram ID (send `/myid` to the bot).
2. In a private chat with the bot, load a whole custom emoji pack: `/premium pack PackName` (the name from a `t.me/addemoji/PackName` link). Every emoji the bot already uses that also exists in the pack is swapped for its premium version in messages and on button icons.
3. Or send `/premium learn` followed by premium emoji (or reply to a message that has them) to map them one by one.
4. `/premium on`, `/premium off` and `/premium reset` control it. If Telegram rejects the emoji the bot falls back to normal ones and switches itself off after three failures.
5. On Render's free plan the database is wiped on deploy. Run `/premium export` and save the value it prints as the `PREMIUM_EMOJI_MAP` environment variable to keep your emoji.

Only messages sent with HTML formatting (the scorecard, menus, lobby screens) and button labels use premium emoji; short plain-text replies keep normal emoji.

## What's new in this update

- IPL squads refreshed to the 2027 post-auction lists; 8 Big Bash teams added (`/playbbl`, `/vsbotbbl`).
- 50-over matches with ODI pacing (about 260 runs on average).
- A new scorecard message after every over; the old one is deleted. Commentary, sledging and milestone messages are hidden unless the host turns on `/chatty`. The final scorecard now includes the match awards.
- `/daily` coin reward, premium emoji support, and wider PNG titles for long team names.

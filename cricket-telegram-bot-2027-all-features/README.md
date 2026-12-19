# Cricket Simulator Telegram Bot (2027 Edition)

A Python Telegram bot for multiplayer and single-player cricket using only Python's standard library. Supports International, IPL 2027, and BBL 2026-27 matches, 2/5/10/20/50-over formats, dynamic over-by-over scorecard replacement, and Telegram custom/premium emoji support.

## What's New
- **50-Over Matches:** Play full ODI-style 50-over games with dynamic bowler caps (10 overs per bowler).
- **BBL 2026-27 Squads:** All 8 Big Bash League teams added (`/playbbl`, `/vsbotbbl`).
- **2027 Squad Refresh:** Updated International and IPL 2027 starter rosters.
- **Scorecard-Only Mode:** Verbose ball-by-ball commentary hidden; only the clean, live scorecard is shown.
- **Dynamic Over Messages:** After each completed over, the previous bot scorecard message is deleted and a fresh one is sent at the bottom of the chat.
- **Premium Emoji Support:** Uses `<tg-emoji emoji-id="...">` entities with automatic standard-emoji fallbacks.

## Commands
- `/start` — Main menu & format overview
- `/playint` — Group multiplayer International match
- `/playipl` — Group multiplayer IPL 2027 match
- `/playbbl` — Group multiplayer BBL 2026-27 match
- `/vsbot` — Single-player vs Bot (International)
- `/vsbotipl` — Single-player vs Bot (IPL 2027)
- `/vsbotbbl` — Single-player vs Bot (BBL 2026-27)
- `/refresh` — Redraw active scorecard
- `/cancel` — Cancel current match (host only)
- `/ping` — Bot health check
- `/members` — Group member count
- `/help` — Command reminder

## Run Locally
```sh
python3 -m unittest discover -s test -v
python3 -m src.bot
```

Set `TELEGRAM_BOT_TOKEN` in your environment before running `python3 -m src.bot`.
For TLS inspection proxies, set `TELEGRAM_SSL_VERIFY=false`.

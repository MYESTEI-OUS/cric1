# VYBE Cricket Bot & Mini App Backend

Feature-rich Telegram cricket simulation bot built with **Node.js**, **grammY**, and **Firebase Firestore**.

## Included Features
- **Master Player DB & Admin Commands**: `/addplayer`, `/editplayer`, `/listplayers` with `OVR`, `BAT`, `BOWL`, `POP` (1–100), roles (`BAT`, `WK`, `AR`, `BOWL`), `preview_url` (`.m4a` walk-up audio), and `admin_audit_logs`.
- **Economy & Claims**: `/start` hub with in-place editing, idempotent `/claim` (POP-weighted cooldown), `/daily`, `/gspin`, `/shred` (card salvage), duplicate fusion, and market escrow/tax helpers.
- **Custom & Classic XI**: `/myxi` with `OVR`, `AVG`, `CHEM`, shape breakdown, and Mini App deep-link.
- **Dynamic Match Engine**: Delete-and-repost over loop (`live_message_id`), `S`/`NS` rotation, Impact sub, DRS review, Dew/Pitch modifiers, clutch `POP`, AFK auto-pick, Super Over tiebreaker, dual-consent Auto-Play, and `vs VYBE AI` sparring.
- **Telegram FX & Guardrails**: Custom-emoji registry with fallback, reaction downgrade pipeline, sticker batching, `config/game_flags` kill switches, and distributed `state_version` + `lock_expires_at` Firestore leases.
- **Social & Retention**: Inline `@bot challenge`, H2H rivalry banners, spectator polls, 4/8-player tournaments with NRR, Clans, Quests/Season Pass, Telegram Stars invoices, and orphaned-lobby sweeper.

## Quick Start
1. `npm install`
2. Copy `.env.example` to `.env` and fill your credentials.
3. `npm run seed` to populate sample players (including Sidhu Moose Wala, Karan Aujla, Navaan Sandhu catalog hooks).
4. `npm start` to launch the bot.

import "dotenv/config";
import { Bot, InlineKeyboard } from "grammy";
import { db, FieldValue } from "./config/firebase.js";
import { getGameFlags, isAdmin } from "./config/flags.js";
import { getEmojiRegistry, renderEmoji, safeReact } from "./services/emojiService.js";
import { ensureUser, claimHourlyPlayer, addOrEditPlayerAdmin } from "./services/economyService.js";
import { runWithLease } from "./services/lockService.js";
import { simulateOver } from "./engine/matchEngine.js";
import { swapOverMessage, formatOverCard } from "./services/messageService.js";
import { sweepOrphanedMatches } from "./jobs/sweeper.js";

const bot = new Bot(process.env.BOT_TOKEN);

bot.command("start", async (ctx) => {
  const user = await ensureUser(ctx.from.id, ctx.from.username || ctx.from.first_name);
  const registry = await getEmojiRegistry();
  const squadCount = Object.keys(user.squad_copies || {}).length;

  const text = [
    `🏏 Welcome back, <b>${escapeHtml(ctx.from.first_name || "Player")}</b>!`,
    `Team <b>${escapeHtml(user.team_name)}</b>`,
    `${renderEmoji(registry, "coins")} Coins <b>${(user.coins || 0).toLocaleString()}</b> ` +
      `${renderEmoji(registry, "gems")} Gems <b>${(user.gems || 0).toLocaleString()}</b> ` +
      `👥 Squad <b>${squadCount} players</b>`,
    `🏏 Record <b>${user.wins || 0} W / ${user.losses || 0} L</b> ` +
      `${renderEmoji(registry, "streak")} Login streak <b>${user.login_streak || 1} days</b>`,
    "",
    `🎁 <b>Ready for you now</b>`,
    `- 📅 Daily reward — /daily`,
    `- 🎴 Lucky Card Pick — /gspin`,
    `- ⏰ Hourly claim — /claim`,
    `- 📦 Free Pack — the Mini App`,
    "",
    `All commands: /commands · Guide: /howto`
  ].join("\n");

  const kb = new InlineKeyboard()
    .text("⏰ Hourly Claim", "cb_claim")
    .text("👥 My XI", "cb_myxi")
    .row()
    .url("📦 Open Mini App", process.env.MINI_APP_URL || "https://t.me");

  await ctx.reply(text, { parse_mode: "HTML", reply_markup: kb });
});

bot.command("addplayer", async (ctx) => {
  if (!isAdmin(ctx.from.id)) return ctx.reply("Admin only.");
  const raw = ctx.match || "";
  const parts = raw.split("|").map((s) => s.trim());
  if (parts.length < 7) {
    return ctx.reply(
      "Usage:\n/addplayer Name | Flag | Role(BAT/WK/AR/BOWL) | OVR | BAT | BOWL | POP | Franchise(optional)"
    );
  }
  const [name, country_flag, role, ovr, bat, bowl, pop, franchise] = parts;
  const saved = await addOrEditPlayerAdmin(ctx.from.id, {
    name,
    country_flag,
    role,
    ovr,
    bat,
    bowl,
    pop,
    franchise: franchise || null
  });
  await ctx.reply(
    `✅ Saved <b>${escapeHtml(saved.name)}</b> (${saved.role}) · OVR ${saved.ovr} · BAT ${saved.bat} · BOWL ${saved.bowl} · POP ${saved.pop}`,
    { parse_mode: "HTML" }
  );
});

bot.command("claim", async (ctx) => {
  const flags = await getGameFlags();
  if (!flags.claims_enabled) return ctx.reply("Hourly claims are temporarily paused.");

  const hourBucket = Math.floor(Date.now() / (60 * 60 * 1000));
  const idemKey = `claim:${ctx.from.id}:${hourBucket}`;
  const res = await claimHourlyPlayer(ctx.from.id, ctx.from.username, idemKey);

  if (!res.ok && res.reason === "COOLDOWN") {
    const mins = Math.floor(res.remainingSec / 60);
    const secs = res.remainingSec % 60;
    return ctx.reply(`⏳ Next free claim in <b>${mins}m ${secs}s</b>.`, { parse_mode: "HTML" });
  }
  if (!res.ok) return ctx.reply("No active players in database yet.");

  const p = res.player;
  const dupNote = res.isDuplicate ? `\n♻️ Duplicate → +${res.dustBonus} Fusion Dust` : "";
  await ctx.reply(
    `🎉 Claimed <b>${escapeHtml(p.name)}</b> ${p.country_flag || ""} (${p.role})\n` +
      `OVR <b>${p.ovr}</b> · BAT <b>${p.bat}</b> · BOWL <b>${p.bowl}</b> · POP <b>${p.pop}/100</b>${dupNote}`,
    { parse_mode: "HTML" }
  );
});

bot.callbackQuery("cb_claim", async (ctx) => {
  await ctx.answerCallbackQuery();
  const flags = await getGameFlags();
  if (!flags.claims_enabled) return ctx.reply("Hourly claims are temporarily paused.");
  const hourBucket = Math.floor(Date.now() / (60 * 60 * 1000));
  const res = await claimHourlyPlayer(ctx.from.id, ctx.from.username, `claim:${ctx.from.id}:${hourBucket}`);
  if (!res.ok) return ctx.reply("⏳ Still on cooldown.");
  await ctx.reply(`🎉 Claimed <b>${escapeHtml(res.player.name)}</b> (POP ${res.player.pop}/100)!`, { parse_mode: "HTML" });
});

bot.command("simover", async (ctx) => {
  const matchId = (ctx.match || "").trim();
  if (!matchId) return ctx.reply("Usage: /simover <match_id>");

  const matchRef = db.collection("matches").doc(matchId);
  const registry = await getEmojiRegistry();

  let updatedMatch;
  try {
    await runWithLease(matchRef, String(ctx.from.id), 15_000, async (tx, match, nextVersion) => {
      const sim = simulateOver(match, match.current_bowler_id);
      updatedMatch = { ...match, ...sim, state_version: nextVersion };
      tx.update(matchRef, {
        ...sim,
        updated_at: FieldValue.serverTimestamp()
      });
    });
  } catch (err) {
    return ctx.reply(`Could not simulate over: ${err.message}`);
  }

  const kb = new InlineKeyboard()
    .text("⚙️ Manage match", `mgr:${matchId}`)
    .text("📊 View Match", `view:${matchId}`);

  const logos = await getTeamLogos();
  const html = formatOverCard(updatedMatch, registry, logos, true);
  const msgState = await swapOverMessage(bot, updatedMatch, html, kb);
  await matchRef.update(msgState);

  if (updatedMatch.stickerKeys?.includes("wicket")) {
    await safeReact(bot.api, updatedMatch.chat_id, msgState.live_message_id, null, "🔥");
  }
});

bot.command("commands", (ctx) =>
  ctx.reply("/start · /claim · /addplayer · /simover <match_id> · /howto")
);

bot.command("howto", (ctx) =>
  ctx.reply("Use /claim every hour for a POP-weighted player, /addplayer as admin to populate the DB, and /simover <id> for dynamic over swaps.")
);

setInterval(() => {
  sweepOrphanedMatches(bot).catch(() => {});
}, 60 * 60 * 1000);

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}


import { IPL_2027_SQUADS } from "./data/ipl2027Squads.js";
import { getDraft, toggleDraftPlayer, lockMatchXI } from "./services/xiService.js";
import { createMatch } from "./services/matchFlowService.js";

bot.command("ipl27", async (ctx) => {
  const code = (ctx.match || "").trim().toUpperCase();
  const codes = Object.keys(IPL_2027_SQUADS);

  if (!code || !IPL_2027_SQUADS[code]) {
    const kb = new InlineKeyboard();
    codes.forEach((c, i) => {
      const t = IPL_2027_SQUADS[c];
      kb.text(`${c} (${t.total_count})`, `ipl27_open:${c}`);
      if ((i + 1) % 2 === 0) kb.row();
    });
    return ctx.reply("🏏 <b>IPL 2027 Complete Squads</b> — pick a franchise to select your 11:", {
      parse_mode: "HTML",
      reply_markup: kb
    });
  }

  await renderIplDraftKeyboard(ctx, code, false);
});

bot.command("ipl27vs", async (ctx) => {
  const parts = (ctx.match || "").trim().toUpperCase().split(/\s+/);
  const teamA = parts[0];
  const teamB = parts[1];
  const isBot = parts[2] === "BOT" || ctx.chat?.type === "private";

  if (!IPL_2027_SQUADS[teamA] || !IPL_2027_SQUADS[teamB]) {
    return ctx.reply("Usage: /ipl27vs MI CSK [bot]");
  }

  const match = await createMatch({
    chatId: ctx.chat.id,
    chatType: ctx.chat.type || "supergroup",
    hostId: ctx.from.id,
    guestId: isBot ? "VYBE_BOT" : null,
    mode: "IPL_2027",
    isBotMatch: isBot
  });

  const aiSquad = IPL_2027_SQUADS[teamB].players.slice(0, 11);
  await lockMatchXI(match.id, "guest", teamB, ctx.from.id).catch(() => {});
  await ctx.reply(
    `🏏 <b>IPL 2027 Match #${match.match_id}</b> (${teamA} vs ${teamB}) created!\n` +
      `Lock your 11 with <code>/ipl27 ${teamA}</code> (AI ${teamB} pool: ${aiSquad.length} starters).`,
    { parse_mode: "HTML" }
  );
});

bot.command("vsbot", async (ctx) => {
  const diff = ((ctx.match || "").trim() || "STANDARD").toUpperCase();
  const match = await createMatch({
    chatId: ctx.chat.id,
    chatType: ctx.chat.type || "supergroup",
    hostId: ctx.from.id,
    mode: "IPL_2027",
    isBotMatch: true,
    botDifficulty: ["CAUTIOUS", "STANDARD", "AGGRESSIVE"].includes(diff) ? diff : "STANDARD"
  });
  await ctx.reply(
    `🤖 <b>20-Over vs VYBE Bot</b> match <code>${match.id}</code> started! Use <code>/simover ${match.id}</code> to play over-by-over.`,
    { parse_mode: "HTML" }
  );
});

bot.callbackQuery(/^ipl27_open:([A-Z]+)$/, async (ctx) => {
  const code = ctx.match[1];
  await ctx.answerCallbackQuery();
  await renderIplDraftKeyboard(ctx, code, true);
});

bot.callbackQuery(/^ipl27_toggle:([A-Z]+):(\d+)$/, async (ctx) => {
  const code = ctx.match[1];
  const idx = Number(ctx.match[2]);
  await toggleDraftPlayer(ctx.from.id, code, idx);
  await ctx.answerCallbackQuery({ text: "Updated XI selection" });
  await renderIplDraftKeyboard(ctx, code, true);
});

async function renderIplDraftKeyboard(ctx, code, isEdit) {
  const team = IPL_2027_SQUADS[code];
  const draft = await getDraft(ctx.from.id, code);
  const selectedSet = new Set(draft.selected_indices || []);
  const overseasCount = team.players.filter((p, i) => selectedSet.has(i) && p.is_overseas).length;

  const kb = new InlineKeyboard();
  team.players.forEach((p, i) => {
    const mark = selectedSet.has(i) ? "✅" : "⬜";
    const os = p.is_overseas ? "✈️" : "";
    kb.text(`${mark} ${p.name}${os}`, `ipl27_toggle:${code}:${i}`);
    if ((i + 1) % 2 === 0) kb.row();
  });

  const text =
    `<b>${team.name} (${code})</b> — Squad: ${team.total_count} ` +
    `(R:${team.retained_count} / A:${team.auction_count} / T:${team.trade_count})\n` +
    `Selected: <b>${selectedSet.size}/11</b> · Overseas: <b>${overseasCount}/4</b>`;

  if (isEdit && ctx.callbackQuery?.message) {
    await ctx.editMessageText(text, { parse_mode: "HTML", reply_markup: kb }).catch(() => {});
  } else {
    await ctx.reply(text, { parse_mode: "HTML", reply_markup: kb });
  }
}


import { getTeamLogos, renderTeamLogo, setTeamPremiumLogo } from "./services/teamLogoService.js";
import { ensureIpl27Season } from "./services/seasonService.js";
import { swapImpactPlayer, validateBowlerSelection } from "./services/xiService.js";

bot.command("setteamlogo", async (ctx) => {
  if (!isAdmin(ctx.from.id)) return ctx.reply("Admin only.");
  const parts = (ctx.match || "").trim().split(/\s+/);
  const teamCode = (parts[0] || "").toUpperCase();
  const customEmojiId = parts[1] || null;
  const fallback = parts[2] || null;
  if (!teamCode || !customEmojiId) {
    return ctx.reply("Usage: /setteamlogo <TEAM_CODE> <custom_emoji_id> [fallback_emoji]");
  }
  await setTeamPremiumLogo(ctx.from.id, teamCode, customEmojiId, fallback);
  await ctx.reply(`✅ Updated premium logo for <b>${teamCode}</b> → <code>${escapeHtml(customEmojiId)}</code>`, {
    parse_mode: "HTML"
  });
});

bot.command("standings", async (ctx) => {
  const season = await ensureIpl27Season(ctx.chat.id);
  const logos = await getTeamLogos();
  const rows = Object.values(season.table || {}).sort((a, b) =>
    (b.points - a.points) || (b.nrr - a.nrr)
  );
  const lines = rows.map((r, i) => {
    const logo = renderTeamLogo(logos, r.code, { allowCustom: true });
    return `${i + 1}. ${logo} <b>${r.code}</b> — ${r.points} pts (${r.won}W/${r.lost}L) · NRR ${r.nrr >= 0 ? "+" : ""}${r.nrr}`;
  });
  await ctx.reply(`🏆 <b>IPL 2027 Points Table</b>\n` + lines.join("\n"), { parse_mode: "HTML" });
});

bot.command("impact", async (ctx) => {
  const parts = (ctx.match || "").trim().split(/\s+/);
  const [matchId, side, outgoingId] = parts;
  if (!matchId || !side || !outgoingId) {
    return ctx.reply("Usage: /impact <match_id> <host|guest> <outgoing_player_id>");
  }
  const res = await swapImpactPlayer(matchId, side.toLowerCase(), outgoingId);
  if (!res.ok) return ctx.reply(`Impact swap failed: ${res.error}`);
  await ctx.reply(
    `🔄 Impact Sub: <b>${escapeHtml(res.incoming.name)}</b> IN for <b>${escapeHtml(res.outgoing.name)}</b>`,
    { parse_mode: "HTML" }
  );
});

bot.command("walkup", async (ctx) => {
  const query = (ctx.match || "").trim().toLowerCase();
  if (!query) return ctx.reply("Usage: /walkup <player_name>");
  const snap = await db.collection("players").where("active", "==", true).get();
  const match = snap.docs
    .map((d) => d.data())
    .find((p) => String(p.name || "").toLowerCase().includes(query) && p.preview_url);
  if (!match) return ctx.reply("No walk-up .m4a preview found for that player.");
  await ctx.replyWithAudio(match.preview_url, { title: `${match.name} — Walk-Up` });
});

bot.start();

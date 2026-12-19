import { renderTeamLogo } from "./teamLogoService.js";

export async function swapOverMessage(bot, match, html, keyboard, stickerFileIds = []) {
  const toDelete = [match.live_message_id, ...(match.last_sticker_ids || [])].filter(Boolean);

  if (toDelete.length === 1) {
    await bot.api.deleteMessage(match.chat_id, toDelete[0]).catch(() => {});
  } else if (toDelete.length > 1) {
    await bot.api.deleteMessages(match.chat_id, toDelete).catch(() => {});
  }

  const sent = await bot.api.sendMessage(match.chat_id, html, {
    parse_mode: "HTML",
    reply_markup: keyboard
  });

  const sentStickers = [];
  for (const fileId of stickerFileIds.slice(0, 4)) {
    try {
      const s = await bot.api.sendSticker(match.chat_id, fileId);
      sentStickers.push(s.message_id);
    } catch {
      // Skip invalid sticker IDs
    }
  }

  return {
    live_message_id: sent.message_id,
    last_sticker_ids: sentStickers
  };
}

export function formatOverCard(match, registry, logos = {}, allowCustom = true) {
  const overs = `${Math.floor((match.balls_bowled || 0) / 6)}.${(match.balls_bowled || 0) % 6}`;
  const strip = (match.last_over_balls || [])
    .map((k) => registry?.[k]?.fallback || k)
    .join(" ");

  const batCode = match.batting_team_code || match.xi_host?.team_code || "MI";
  const bowlCode = match.bowling_team_code || match.xi_guest?.team_code || "CSK";
  const batLogo = renderTeamLogo(logos, batCode, { allowCustom, withBadge: true });
  const bowlLogo = renderTeamLogo(logos, bowlCode, { allowCustom, withBadge: true });

  const lines = [
    `${batLogo} <b>${batCode}</b> vs ${bowlLogo} <b>${bowlCode}</b> · Match #${match.match_id}`,
    `${match.pitch_profile || "Balanced"} Pitch${match.dew_active ? " · 💧 Dew" : ""}${match.free_hit ? " · ⚡ FREE HIT" : ""}`,
    `<b>Score:</b> ${match.runs || 0}/${match.wickets || 0} (${overs}/${match.overs_limit || 20})`,
    `<b>Last over:</b> ${strip || "-"}`,
    "",
    `<b>Commentary:</b>`,
    ...(match.commentary_log || []).slice(-3)
  ];
  return lines.join("\n");
}

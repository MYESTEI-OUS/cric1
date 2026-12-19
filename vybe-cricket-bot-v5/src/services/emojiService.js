import { db } from "../config/firebase.js";

let cachedRegistry = null;
let lastLoaded = 0;

const FALLBACK_MAP = {
  bat: "🏏",
  bowl: "🎯",
  wk: "🧤",
  ar: "⚡",
  coins: "🪙",
  gems: "💎",
  streak: "🔥",
  dot: "0️⃣",
  run_1: "1️⃣",
  run_2: "2️⃣",
  run_3: "3️⃣",
  run_4: "4️⃣",
  run_6: "6️⃣",
  wd: "WD",
  nb: "NB",
  ot: "OT",
  wicket: "🟥"
};

export async function getEmojiRegistry() {
  const now = Date.now();
  if (cachedRegistry && now - lastLoaded < 30_000) return cachedRegistry;
  const snap = await db.collection("config").doc("emoji_registry").get();
  cachedRegistry = snap.exists ? snap.data() : {};
  lastLoaded = now;
  return cachedRegistry;
}

export function renderEmoji(registry, key, { allowCustom = true } = {}) {
  const entry = registry?.[key];
  const fallback = entry?.fallback || FALLBACK_MAP[key] || "";
  if (allowCustom && entry?.customId) {
    return `<tg-emoji emoji-id="${entry.customId}">${fallback}</tg-emoji>`;
  }
  return fallback;
}

export async function safeReact(api, chatId, messageId, customEmojiId, fallbackEmoji = "🔥") {
  try {
    if (customEmojiId) {
      await api.setMessageReaction(chatId, messageId, [
        { type: "custom_emoji", custom_emoji_id: customEmojiId }
      ]);
      return;
    }
  } catch {
    // Downgrade to standard reaction emoji
  }
  try {
    await api.setMessageReaction(chatId, messageId, [
      { type: "emoji", emoji: fallbackEmoji }
    ]);
  } catch {
    // Ignore if chat/message disallows reactions
  }
}

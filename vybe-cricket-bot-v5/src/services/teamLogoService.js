import { db, FieldValue } from "../config/firebase.js";

export const DEFAULT_TEAM_LOGOS = {
  CSK: { code: "CSK", name: "Chennai Super Kings", customEmojiId: null, fallback: "🦁", badge: "💛", accent: "YELLOW" },
  DC:  { code: "DC",  name: "Delhi Capitals",        customEmojiId: null, fallback: "🦅", badge: "🔵", accent: "BLUE" },
  GT:  { code: "GT",  name: "Gujarat Titans",        customEmojiId: null, fallback: "🛡️", badge: "🩵", accent: "NAVY" },
  KKR: { code: "KKR", name: "Kolkata Knight Riders", customEmojiId: null, fallback: "⚔️", badge: "🟣", accent: "PURPLE" },
  LSG: { code: "LSG", name: "Lucknow Super Giants",  customEmojiId: null, fallback: "🦖", badge: "🔷", accent: "CYAN" },
  MI:  { code: "MI",  name: "Mumbai Indians",        customEmojiId: null, fallback: "🌀", badge: "💙", accent: "ROYAL_BLUE" },
  PBKS:{ code: "PBKS",name: "Punjab Kings",          customEmojiId: null, fallback: "🦁", badge: "❤️", accent: "CRIMSON" },
  RR:  { code: "RR",  name: "Rajasthan Royals",      customEmojiId: null, fallback: "👑", badge: "🩷", accent: "PINK" },
  RCB: { code: "RCB", name: "Royal Challengers",     customEmojiId: null, fallback: "🐉", badge: "🔴", accent: "RED" },
  SRH: { code: "SRH", name: "Sunrisers Hyderabad",   customEmojiId: null, fallback: "🔥", badge: "🧡", accent: "ORANGE" }
};

let cachedLogos = null;
let lastLoaded = 0;

export async function getTeamLogos() {
  const now = Date.now();
  if (cachedLogos && now - lastLoaded < 30_000) return cachedLogos;
  const snap = await db.collection("config").doc("team_logos").get();
  const stored = snap.exists ? snap.data() : {};
  const merged = {};
  for (const code of Object.keys(DEFAULT_TEAM_LOGOS)) {
    merged[code] = { ...DEFAULT_TEAM_LOGOS[code], ...(stored[code] || {}) };
  }
  cachedLogos = merged;
  lastLoaded = now;
  return merged;
}

export function renderTeamLogo(logos, code, { allowCustom = true, withBadge = false } = {}) {
  const upper = String(code || "").toUpperCase();
  const entry = logos?.[upper] || DEFAULT_TEAM_LOGOS[upper] || { fallback: "🏏", badge: "" };
  const logoHtml = allowCustom && entry.customEmojiId
    ? `<tg-emoji emoji-id="${entry.customEmojiId}">${entry.fallback}</tg-emoji>`
    : entry.fallback;
  return withBadge && entry.badge ? `${entry.badge} ${logoHtml}` : logoHtml;
}

export async function setTeamPremiumLogo(adminId, code, customEmojiId, fallback = null) {
  const upper = String(code || "").toUpperCase();
  if (!DEFAULT_TEAM_LOGOS[upper]) throw new Error("UNKNOWN_TEAM_CODE");
  const patch = {
    [`${upper}.customEmojiId`]: customEmojiId || null,
    updated_at: FieldValue.serverTimestamp()
  };
  if (fallback) patch[`${upper}.fallback`] = fallback;
  await db.collection("config").doc("team_logos").set(patch, { merge: true });
  await db.collection("admin_audit_logs").add({
    admin_id: String(adminId),
    action: "SET_TEAM_LOGO",
    target_id: upper,
    after_json: { code: upper, customEmojiId, fallback },
    timestamp: FieldValue.serverTimestamp()
  });
  cachedLogos = null;
}

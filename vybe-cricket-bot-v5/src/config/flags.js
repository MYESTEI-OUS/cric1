import { db } from "./firebase.js";

const DEFAULT_FLAGS = {
  claims_enabled: true,
  market_enabled: true,
  autoplay_enabled: true,
  stars_enabled: true,
  ai_sparring_enabled: true,
  engine_version: "1.0.0",
  active_event_id: null
};

let cachedFlags = null;
let lastFetch = 0;

export async function getGameFlags() {
  const now = Date.now();
  if (cachedFlags && now - lastFetch < 10_000) return cachedFlags;
  const snap = await db.collection("config").doc("game_flags").get();
  cachedFlags = snap.exists ? { ...DEFAULT_FLAGS, ...snap.data() } : DEFAULT_FLAGS;
  lastFetch = now;
  return cachedFlags;
}

export function isAdmin(userId) {
  const ids = (process.env.ADMIN_IDS || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return ids.includes(String(userId));
}

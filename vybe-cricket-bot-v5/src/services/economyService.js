import { db, FieldValue, Timestamp } from "../config/firebase.js";

const VALID_ROLES = new Set(["BAT", "WK", "AR", "BOWL"]);

export function computePopWeight(pop, exponent = 1.5) {
  const clamped = Math.max(1, Math.min(100, Number(pop) || 50));
  return Math.pow(Math.max(1, 101 - clamped), exponent);
}

export function pickWeightedPlayer(players, exponent = 1.5) {
  const active = players.filter((p) => p.active !== false);
  if (!active.length) return null;
  const weights = active.map((p) => computePopWeight(p.pop, exponent));
  const total = weights.reduce((a, b) => a + b, 0);
  let r = Math.random() * total;
  for (let i = 0; i < active.length; i++) {
    r -= weights[i];
    if (r <= 0) return active[i];
  }
  return active[active.length - 1];
}

export async function ensureUser(userId, username = "") {
  const ref = db.collection("users").doc(String(userId));
  const snap = await ref.get();
  if (!snap.exists) {
    const initial = {
      user_id: String(userId),
      username,
      team_name: `${username || "vybe"} strikers`,
      coins: 5000,
      gems: 100,
      wins: 0,
      losses: 0,
      login_streak: 1,
      last_login_date: new Date().toISOString().slice(0, 10),
      last_daily_at: null,
      last_spin_at: null,
      last_claim_at: null,
      owned_players: [],
      squad_copies: {},
      active_xi: [],
      xi_presets: { preset_1: [], preset_2: [], preset_3: [] },
      fusion_dust: 0,
      fitness_charges: 3,
      commentary_lang: "en",
      division: "CLUB",
      rating_points: 1000,
      hub_message_id: null,
      hub_chat_id: null,
      created_at: FieldValue.serverTimestamp()
    };
    await ref.set(initial);
    return initial;
  }
  return snap.data();
}

export async function claimHourlyPlayer(userId, username, idempotencyKey) {
  const userRef = db.collection("users").doc(String(userId));
  const playersSnap = await db.collection("players").where("active", "==", true).get();
  const pool = playersSnap.docs.map((d) => ({ id: d.id, ...d.data() }));
  if (!pool.length) return { ok: false, reason: "EMPTY_POOL" };

  const picked = pickWeightedPlayer(pool, 1.5);
  const nowMs = Date.now();
  const cooldownMs = 60 * 60 * 1000;

  return db.runTransaction(async (tx) => {
    const snap = await tx.get(userRef);
    const data = snap.exists ? snap.data() : await ensureUser(userId, username);

    if (idempotencyKey && data.processed_idempotency_keys?.[idempotencyKey]) {
      return { ok: true, idempotent: true, player: data.processed_idempotency_keys[idempotencyKey].player };
    }

    const lastMs = data.last_claim_at?.toMillis?.() || 0;
    if (nowMs - lastMs < cooldownMs) {
      const remainingSec = Math.ceil((cooldownMs - (nowMs - lastMs)) / 1000);
      return { ok: false, reason: "COOLDOWN", remainingSec };
    }

    const currentCopies = data.squad_copies?.[picked.id] || 0;
    const isDuplicate = currentCopies > 0;
    const dustBonus = isDuplicate ? Math.max(5, Math.round((101 - picked.pop) / 3)) : 0;

    const updates = {
      last_claim_at: Timestamp.fromMillis(nowMs),
      owned_players: FieldValue.arrayUnion(picked.id),
      [`squad_copies.${picked.id}`]: currentCopies + 1,
      fusion_dust: (data.fusion_dust || 0) + dustBonus
    };
    if (idempotencyKey) {
      updates[`processed_idempotency_keys.${idempotencyKey}`] = {
        player: picked,
        created_at: Timestamp.fromMillis(nowMs)
      };
    }

    tx.set(userRef, updates, { merge: true });
    return { ok: true, player: picked, isDuplicate, dustBonus };
  });
}

export async function addOrEditPlayerAdmin(adminId, payload) {
  const role = String(payload.role || "").toUpperCase();
  if (!VALID_ROLES.has(role)) throw new Error("INVALID_ROLE");

  const id = payload.id || `p_${payload.name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}_${Date.now().toString(36)}`;
  const ref = db.collection("players").doc(id);

  return db.runTransaction(async (tx) => {
    const beforeSnap = await tx.get(ref);
    const before = beforeSnap.exists ? beforeSnap.data() : null;

    const docData = {
      id,
      name: payload.name,
      stylized_name: payload.stylized_name || payload.name.toLowerCase(),
      country_flag: payload.country_flag || "🏏",
      role,
      ovr: clampInt(payload.ovr, 1, 99, 75),
      bat: clampInt(payload.bat, 1, 99, 70),
      bowl: clampInt(payload.bowl, 1, 99, 50),
      pop: clampInt(payload.pop, 1, 100, 50),
      franchise: payload.franchise || null,
      preview_url: payload.preview_url || null,
      active: payload.active !== false,
      updated_at: FieldValue.serverTimestamp()
    };

    tx.set(ref, docData, { merge: true });

    const auditRef = db.collection("admin_audit_logs").doc();
    tx.set(auditRef, {
      admin_id: String(adminId),
      action: before ? "EDIT_PLAYER" : "ADD_PLAYER",
      target_id: id,
      before_json: before,
      after_json: docData,
      timestamp: FieldValue.serverTimestamp()
    });

    return docData;
  });
}

function clampInt(val, min, max, fallback) {
  const n = Number(val);
  if (Number.isNaN(n)) return fallback;
  return Math.max(min, Math.min(max, Math.round(n)));
}

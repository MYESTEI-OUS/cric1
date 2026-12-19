import { db, FieldValue } from "../config/firebase.js";
import { IPL_2027_SQUADS } from "../data/ipl2027Squads.js";
import { IPL_2027_OVERRIDES } from "../data/ipl2027Overrides.js";

export function getCalibratedSquad(teamCode) {
  const team = IPL_2027_SQUADS[teamCode];
  if (!team) return null;
  const players = (team.players || []).map((p) => {
    const ov = IPL_2027_OVERRIDES[p.name] || {};
    return {
      ...p,
      role: ov.role || p.role,
      ovr: ov.ovr ?? p.ovr,
      bat: ov.bat ?? p.bat,
      bowl: ov.bowl ?? p.bowl,
      pop: ov.pop ?? p.pop,
      is_captain: Boolean(ov.is_captain),
      is_spinner: Boolean(ov.is_spinner)
    };
  });
  return { ...team, players };
}

export function validatePlayingXI(players = [], { enforceOverseasCap = false } = {}) {
  const uniqueIds = [...new Set(players.map((p) => p.id))];
  if (uniqueIds.length !== 11) {
    return { ok: false, error: `Need exactly 11 unique players (selected ${uniqueIds.length}).` };
  }
  const overseasCount = players.filter((p) => p.is_overseas).length;
  if (enforceOverseasCap && overseasCount > 4) {
    return { ok: false, error: `IPL 2027 XI allows max 4 overseas players (got ${overseasCount}).` };
  }
  return { ok: true, overseasCount };
}

export function validateBowlerSelection(match, bowlerId) {
  if (match.last_bowler_id && match.last_bowler_id === bowlerId) {
    return { ok: false, error: "Same bowler cannot bowl consecutive overs." };
  }
  const maxOvers = match.innings === "SUPER_OVER" ? 1 : 4;
  const used = Number(match.bowler_overs?.[bowlerId] || 0);
  if (used >= maxOvers) {
    return { ok: false, error: `Bowler quota reached (${used}/${maxOvers} overs).` };
  }
  return { ok: true, used, maxOvers };
}

export async function getDraft(userId, teamCode) {
  const ref = db.collection("xi_drafts").doc(`${userId}_${teamCode}`);
  const snap = await ref.get();
  if (snap.exists) return snap.data();
  const team = getCalibratedSquad(teamCode);
  const initialIndices = Array.from({ length: Math.min(11, team.players.length) }, (_, i) => i);
  const doc = {
    user_id: String(userId),
    team_code: teamCode,
    selected_indices: initialIndices,
    captain_index: 0,
    vc_index: 1,
    impact_index: team.players.length > 11 ? 11 : null,
    updated_at: FieldValue.serverTimestamp()
  };
  await ref.set(doc);
  return doc;
}

export async function toggleDraftPlayer(userId, teamCode, index) {
  const ref = db.collection("xi_drafts").doc(`${userId}_${teamCode}`);
  const draft = await getDraft(userId, teamCode);
  const set = new Set(draft.selected_indices || []);
  if (set.has(index)) {
    set.delete(index);
  } else if (set.size < 11) {
    set.add(index);
  }
  const selected_indices = [...set].sort((a, b) => a - b);
  await ref.set({ selected_indices, updated_at: FieldValue.serverTimestamp() }, { merge: true });
  return { ...draft, selected_indices };
}

export async function lockMatchXI(matchId, side, teamCode, userId) {
  const team = getCalibratedSquad(teamCode);
  const draft = await getDraft(userId, teamCode);
  const selected = (draft.selected_indices || []).map((i) => team.players[i]).filter(Boolean);
  const check = validatePlayingXI(selected, { enforceOverseasCap: true });
  if (!check.ok) return check;

  const captain = team.players[draft.captain_index] || selected[0];
  const vc = team.players[draft.vc_index] || selected[1];
  const impactSub =
    draft.impact_index !== null && team.players[draft.impact_index]
      ? team.players[draft.impact_index]
      : null;

  await db.collection("matches").doc(matchId).set({
    [`xi_${side}`]: {
      team_code: teamCode,
      team_name: team.name,
      player_ids: selected.map((p) => p.id),
      players: selected,
      captain_id: captain.id,
      vc_id: vc.id,
      impact_sub: impactSub,
      impact_used: false,
      overseas_count: check.overseasCount,
      locked_at: FieldValue.serverTimestamp()
    },
    updated_at: FieldValue.serverTimestamp()
  }, { merge: true });

  return { ok: true, team, selected, overseasCount: check.overseasCount };
}

export async function swapImpactPlayer(matchId, side, outgoingPlayerId) {
  const ref = db.collection("matches").doc(matchId);
  return db.runTransaction(async (tx) => {
    const snap = await tx.get(ref);
    if (!snap.exists) return { ok: false, error: "MATCH_NOT_FOUND" };
    const match = snap.data();
    const xi = match[`xi_${side}`];
    if (!xi || xi.impact_used || !xi.impact_sub) {
      return { ok: false, error: "IMPACT_SUB_UNAVAILABLE" };
    }
    const outgoing = (xi.players || []).find((p) => p.id === outgoingPlayerId);
    if (!outgoing) return { ok: false, error: "OUTGOING_PLAYER_NOT_IN_XI" };

    const nextPlayers = xi.players.map((p) => (p.id === outgoingPlayerId ? xi.impact_sub : p));
    const check = validatePlayingXI(nextPlayers, { enforceOverseasCap: true });
    if (!check.ok) return { ok: false, error: check.error };

    tx.update(ref, {
      [`xi_${side}.players`]: nextPlayers,
      [`xi_${side}.player_ids`]: nextPlayers.map((p) => p.id),
      [`xi_${side}.impact_used`]: true,
      [`xi_${side}.impact_replaced_id`]: outgoingPlayerId,
      updated_at: FieldValue.serverTimestamp()
    });
    return { ok: true, incoming: xi.impact_sub, outgoing };
  });
}

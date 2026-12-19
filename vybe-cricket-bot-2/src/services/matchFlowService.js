import { db, FieldValue } from "../config/firebase.js";
import { selectAiOverTactics } from "../engine/aiTactics.js";

export async function createMatch({
  chatId,
  chatType = "supergroup",
  hostId,
  guestId = null,
  mode = "IPL_2027",
  pitchProfile = "Balanced",
  isBotMatch = false,
  botDifficulty = "STANDARD",
  engineVersion = "1.1.0"
}) {
  const isGroup = chatType === "group" || chatType === "supergroup";
  if (!isGroup && !isBotMatch) {
    throw new Error("GC_MATCH_REQUIRES_GROUP_CHAT");
  }

  const ref = db.collection("matches").doc();
  const matchId = ref.id.slice(0, 6).toUpperCase();
  const tossHeads = Math.random() < 0.5;
  const hostBatsFirst = isBotMatch ? Math.random() < 0.5 : tossHeads;

  const doc = {
    match_id: matchId,
    chat_id: chatId,
    chat_type: chatType,
    host_id: String(hostId),
    guest_id: isBotMatch ? "VYBE_BOT" : guestId ? String(guestId) : null,
    is_bot_match: Boolean(isBotMatch),
    bot_side: isBotMatch ? "GUEST" : null,
    bot_difficulty: botDifficulty,
    mode,
    overs_limit: 20,
    innings: 1,
    status: "LIVE",
    venue: "VYBE Arena",
    pitch_profile: pitchProfile,
    dew_active: false,
    target_runs: null,
    runs: 0,
    wickets: 0,
    balls_bowled: 0,
    host_bats_first: hostBatsFirst,
    striker_id: null,
    non_striker_id: null,
    current_bowler_id: null,
    last_over_balls: [],
    last_sticker_ids: [],
    commentary_log: [
      `Toss: ${tossHeads ? "Heads" : "Tails"} — ${hostBatsFirst ? "Host" : isBotMatch ? "VYBE Bot" : "Guest"} bats first (20 overs).`
    ],
    rng_seed: Math.floor(Math.random() * 1e9),
    engine_version: engineVersion,
    state_version: 0,
    lock_owner: null,
    lock_expires_at: null,
    created_at: FieldValue.serverTimestamp(),
    updated_at: FieldValue.serverTimestamp()
  };

  await ref.set(doc);
  return { id: ref.id, ...doc };
}

export function isBotTurn(match, role) {
  if (!match?.is_bot_match) return false;
  if (role === "BAT") return !match.host_bats_first;
  if (role === "BOWL") return Boolean(match.host_bats_first);
  return false;
}

export function resolveOverPlans(match, humanPlan = {}, context = {}) {
  const aiPlan = selectAiOverTactics(match, { ...context, difficulty: match.bot_difficulty || "STANDARD" });
  return {
    batting_intent: isBotTurn(match, "BAT") ? aiPlan.batting_intent : (humanPlan.batting_intent || "BALANCED"),
    bowling_plan: isBotTurn(match, "BOWL") ? aiPlan.bowling_plan : (humanPlan.bowling_plan || "DEFENSIVE"),
    ai_reason: aiPlan.reason
  };
}

export function advanceInningsState(match, simResult) {
  const oversLimit = Number(match.overs_limit || 20);
  const maxBalls = match.innings === "SUPER_OVER" ? 6 : oversLimit * 6;
  const chasedTarget =
    match.innings === 2 &&
    Number.isFinite(Number(match.target_runs)) &&
    simResult.runs >= Number(match.target_runs);

  const inningsDone = chasedTarget || simResult.wickets >= 10 || simResult.balls_bowled >= maxBalls;
  if (!inningsDone) return { ...simResult, status: "LIVE", innings: match.innings };

  if (match.innings === 1) {
    const targetRuns = simResult.runs + 1;
    const dewActive = Math.random() < 0.55;
    return {
      ...simResult,
      innings_1_score: { runs: simResult.runs, wickets: simResult.wickets, balls: simResult.balls_bowled },
      target_runs: targetRuns,
      dew_active: dewActive,
      innings: 2,
      status: "INNINGS_BREAK",
      runs: 0,
      wickets: 0,
      balls_bowled: 0,
      last_over_balls: [],
      commentary_log: [...simResult.commentary_log, `Innings Break: Target ${targetRuns} in ${oversLimit} overs${dewActive ? " (Dew active)" : ""}.`]
    };
  }

  if (match.innings === 2) {
    const inn1Runs = match.innings_1_score?.runs ?? 0;
    if (simResult.runs === inn1Runs) {
      return {
        ...simResult,
        innings: "SUPER_OVER",
        status: "SUPER_OVER",
        target_runs: inn1Runs + 1,
        runs: 0,
        wickets: 0,
        balls_bowled: 0,
        last_over_balls: [],
        commentary_log: [...simResult.commentary_log, "Scores tied! Entering 1-over Super Over."]
      };
    }
    return { ...simResult, status: "COMPLETED" };
  }

  return { ...simResult, status: "COMPLETED" };
}

import { BATTING_OPTIONS, BOWLING_OPTIONS } from "./matchEngine.js";

export function selectAiBattingPlan(match = {}, options = {}) {
  const difficulty = options.difficulty || match.ai_difficulty || "STANDARD";
  const wicketsLeft = Math.max(0, 10 - Number(match.wickets || 0));
  const ballsBowled = Number(match.balls_bowled || 0);
  const oversLimit = Number(match.overs_limit || 20);
  const ballsLeft = Math.max(1, oversLimit * 6 - ballsBowled);
  const overNum = Math.floor(ballsBowled / 6) + 1;

  const isChasing = Number.isFinite(Number(match.target_runs)) && Number(match.target_runs) > 0;
  const runsNeeded = isChasing ? Math.max(0, Number(match.target_runs) - Number(match.runs || 0)) : null;
  const rrr = isChasing ? (runsNeeded / ballsLeft) * 6 : Number(match.rrr || 0);

  if (wicketsLeft <= 1 && (!isChasing || rrr < 11)) return { batting_intent: "STONEWALL", reason: "protect_final_wicket" };
  if (wicketsLeft <= 2 && overNum < oversLimit - 2 && (!isChasing || rrr < 9.5)) return { batting_intent: "STONEWALL", reason: "collapse_survival" };

  if (isChasing) {
    if (rrr >= 12.5 || (overNum >= oversLimit - 2 && rrr >= 10)) return { batting_intent: "SLOG_FINISH", reason: "high_rrr_finish" };
    if (rrr >= 9.5 && wicketsLeft >= 4) return { batting_intent: "COUNTER_ATTACK", reason: "chase_counter_attack" };
    if (rrr <= 6.2 && wicketsLeft >= 5) return { batting_intent: "ANCHOR", reason: "low_rrr_cruise" };
  }

  if (overNum >= oversLimit - 3 && wicketsLeft >= 3) return { batting_intent: "SLOG_FINISH", reason: "death_overs_push" };
  if (options.recent_wicket && (options.striker?.pop || 50) >= 75 && wicketsLeft >= 5 && difficulty !== "CAUTIOUS") {
    return { batting_intent: "COUNTER_ATTACK", reason: "pop_clutch_counter" };
  }
  if (wicketsLeft <= 4 || (overNum >= 7 && overNum <= 15 && rrr > 0 && rrr < 7.5)) return { batting_intent: "ANCHOR", reason: "steady_partnership" };
  return { batting_intent: BATTING_OPTIONS.BALANCED ? "BALANCED" : "ANCHOR", reason: "default_balance" };
}

export function selectAiBowlingPlan(match = {}, options = {}) {
  const ballsBowled = Number(match.balls_bowled || 0);
  const oversLimit = Number(match.overs_limit || 20);
  const ballsLeft = Math.max(1, oversLimit * 6 - ballsBowled);
  const overNum = Math.floor(ballsBowled / 6) + 1;
  const wicketsLeft = Math.max(0, 10 - Number(match.wickets || 0));
  const pitch = match.pitch_profile || "Balanced";
  const dewActive = Boolean(match.dew_active);

  const isChasing = Number.isFinite(Number(match.target_runs)) && Number(match.target_runs) > 0;
  const runsNeeded = isChasing ? Math.max(0, Number(match.target_runs) - Number(match.runs || 0)) : null;
  const rrr = isChasing ? (runsNeeded / ballsLeft) * 6 : Number(match.rrr || 0);

  if (overNum >= oversLimit - 3) {
    if (isChasing && rrr < 6.5 && wicketsLeft >= 4) return { bowling_plan: "ATTACKING", reason: "hunt_final_wickets" };
    return { bowling_plan: "YORKER_DEATH", reason: "death_yorkers" };
  }
  if (dewActive && isChasing) {
    return rrr >= 10.5 ? { bowling_plan: "YORKER_DEATH", reason: "dew_defend" } : { bowling_plan: "DEFENSIVE", reason: "dew_spin_guard" };
  }
  if (pitch === "Dusty" && !dewActive && (options.striker?.pop || 50) < 75) return { bowling_plan: "SPIN_TRAP", reason: "dusty_grip" };
  if (pitch === "Green" && overNum <= 10) return { bowling_plan: "SHORT_BALL", reason: "green_bounce" };
  if (wicketsLeft <= 2 && isChasing && runsNeeded > 18) return { bowling_plan: "DEFENSIVE", reason: "protect_buffer" };
  if (overNum <= 6 || (isChasing && rrr <= 7.0)) return { bowling_plan: "ATTACKING", reason: "early_breakthrough" };
  return { bowling_plan: BOWLING_OPTIONS.DEFENSIVE ? "DEFENSIVE" : "ATTACKING", reason: "contain_middle" };
}

export function selectAiOverTactics(match = {}, options = {}) {
  return { ...selectAiBattingPlan(match, options), ...selectAiBowlingPlan(match, options) };
}

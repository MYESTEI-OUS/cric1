export const BATTING_OPTIONS = {
  STONEWALL:      { edge: -12, wicketRate: 2.5,  boundaryMult: 0.45, clutchMult: 0.8 },
  ANCHOR:         { edge: -5,  wicketRate: 4.5,  boundaryMult: 0.78, clutchMult: 1.0 },
  BALANCED:       { edge: 0,   wicketRate: 7.0,  boundaryMult: 1.00, clutchMult: 1.0 },
  COUNTER_ATTACK: { edge: 4,   wicketRate: 9.0,  boundaryMult: 1.20, clutchMult: 1.35 },
  SLOG_FINISH:    { edge: 9,   wicketRate: 12.5, boundaryMult: 1.48, clutchMult: 1.25 }
};

export const BOWLING_OPTIONS = {
  DEFENSIVE:    { bowlEdge: 6, wicketMult: 0.72, boundaryMult: 0.72, dewPenalty: 0.5 },
  YORKER_DEATH: { bowlEdge: 7, wicketMult: 0.95, boundaryMult: 0.68, dewPenalty: 0.7 },
  SPIN_TRAP:    { bowlEdge: 5, wicketMult: 1.15, boundaryMult: 0.88, dewPenalty: 1.5 },
  SHORT_BALL:   { bowlEdge: 3, wicketMult: 1.22, boundaryMult: 1.12, dewPenalty: 0.8 },
  ATTACKING:    { bowlEdge: 2, wicketMult: 1.38, boundaryMult: 1.28, dewPenalty: 1.0 }
};

export function resolveTacticalModifiers(match = {}, options = {}) {
  const batKey = BATTING_OPTIONS[options.batting_intent] ? options.batting_intent : "BALANCED";
  const bowlKey = BOWLING_OPTIONS[options.bowling_plan] ? options.bowling_plan : "DEFENSIVE";

  const batCfg = BATTING_OPTIONS[batKey];
  const bowlCfg = BOWLING_OPTIONS[bowlKey];

  const dewFactor = match.dew_active ? bowlCfg.dewPenalty : 0;
  const pitchEdge =
    match.pitch_profile === "Green" ? (bowlKey === "SHORT_BALL" ? 4 : -3) :
    match.pitch_profile === "Dusty" ? (bowlKey === "SPIN_TRAP" ? 5 : -1) :
    match.pitch_profile === "Flat" ? 4 : 0;

  return {
    batKey,
    bowlKey,
    edge: batCfg.edge - bowlCfg.bowlEdge + pitchEdge - dewFactor,
    wicketRate: Math.max(1.5, Math.min(22, batCfg.wicketRate * bowlCfg.wicketMult)),
    boundaryMult: batCfg.boundaryMult * bowlCfg.boundaryMult,
    clutchMult: batCfg.clutchMult
  };
}

export function computeClutchBoost(player, context = {}, clutchMult = 1.0) {
  const pop = Math.max(1, Math.min(100, Number(player?.pop) || 50));
  const isPressure =
    context.over >= 16 ||
    context.isPowerplay ||
    (context.requiredRunRate && context.requiredRunRate >= 10);
  const baseBoost = (pop / 100) * 2.5;
  return (isPressure ? baseBoost * 1.4 : baseBoost * 0.5) * clutchMult;
}

export function simulateOver(match, bowlerId, options = {}) {
  const battingXi = match.batting_xi || [];
  const bowlingXi = match.bowling_xi || [];
  const striker = battingXi.find((p) => p.id === match.striker_id) || battingXi[0] || { id: "b1", name: "Batter 1", bat: 75, pop: 60 };
  const nonStriker = battingXi.find((p) => p.id === match.non_striker_id) || battingXi[1] || { id: "b2", name: "Batter 2", bat: 72, pop: 55 };
  const bowler = bowlingXi.find((p) => p.id === bowlerId) || bowlingXi[0] || { id: "bw1", name: "Bowler 1", bowl: 75, pop: 60 };

  const mods = resolveTacticalModifiers(match, options);

  let currentStriker = { ...striker };
  let currentNonStriker = { ...nonStriker };
  let runs = match.runs || 0;
  let wickets = match.wickets || 0;
  let ballsBowled = match.balls_bowled || 0;
  let legalBalls = 0;
  let freeHit = Boolean(match.free_hit);
  const lastOverBalls = [];
  const commentary = [];
  const stickerKeys = [];

  while (legalBalls < 6 && wickets < 10) {
    const overNum = Math.floor(ballsBowled / 6) + 1;
    const isPowerplay = match.innings !== "SUPER_OVER" && overNum <= 6;
    const ppBonus = isPowerplay ? 3 : 0;

    // Occasional wide / no-ball extra
    const extraRoll = Math.random() * 100;
    if (extraRoll < 2.2) {
      runs += 1;
      lastOverBalls.push("wd");
      commentary.push(`Over ${overNum}.${legalBalls}: WIDE! +1 extra.`);
      continue;
    }
    if (extraRoll < 3.4) {
      runs += 1;
      freeHit = true;
      lastOverBalls.push("nb");
      commentary.push(`Over ${overNum}.${legalBalls}: NO-BALL! Free Hit next delivery.`);
      continue;
    }

    const batClutch = computeClutchBoost(currentStriker, { over: overNum, isPowerplay, requiredRunRate: match.rrr }, mods.clutchMult);
    const bowlClutch = computeClutchBoost(bowler, { over: overNum, isPowerplay, requiredRunRate: match.rrr }, 1.0);
    const edge = (currentStriker.bat + batClutch + ppBonus) - (bowler.bowl + bowlClutch) + mods.edge;

    const r = Math.random() * 100;
    const wicketThreshold = freeHit ? 0 : mods.wicketRate;
    const sixThreshold = wicketThreshold + (12 * mods.boundaryMult) + Math.max(0, edge * 0.22);
    const fourThreshold = sixThreshold + (18 * mods.boundaryMult) + Math.max(0, edge * 0.30);

    if (!freeHit && r < wicketThreshold) {
      wickets += 1;
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("wicket");
      stickerKeys.push("wicket");
      commentary.push(`Over ${overNum}.${legalBalls}: WICKET [${mods.batKey} vs ${mods.bowlKey}]! ${bowler.name} gets ${currentStriker.name}.`);
    } else if (r < sixThreshold) {
      runs += 6;
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("run_6");
      stickerKeys.push("run_6");
      commentary.push(`Over ${overNum}.${legalBalls}: SIX! ${currentStriker.name} launches ${bowler.name}${freeHit ? " (FREE HIT)" : ""}.`);
      freeHit = false;
    } else if (r < fourThreshold) {
      runs += 4;
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("run_4");
      stickerKeys.push("run_4");
      commentary.push(`Over ${overNum}.${legalBalls}: FOUR! ${currentStriker.name} finds the gap${freeHit ? " (FREE HIT)" : ""}.`);
      freeHit = false;
    } else if (r < fourThreshold + 12) {
      runs += 2;
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("run_2");
      commentary.push(`Over ${overNum}.${legalBalls}: 2 runs.`);
      freeHit = false;
    } else if (r < fourThreshold + 44) {
      runs += 1;
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("run_1");
      commentary.push(`Over ${overNum}.${legalBalls}: Quick single.`);
      [currentStriker, currentNonStriker] = [currentNonStriker, currentStriker];
      freeHit = false;
    } else {
      ballsBowled += 1;
      legalBalls += 1;
      lastOverBalls.push("dot");
      commentary.push(`Over ${overNum}.${legalBalls}: Dot ball.`);
      freeHit = false;
    }
  }

  [currentStriker, currentNonStriker] = [currentNonStriker, currentStriker];
  const bowlerOvers = { ...(match.bowler_overs || {}) };
  bowlerOvers[bowler.id] = (bowlerOvers[bowler.id] || 0) + 1;

  return {
    runs,
    wickets,
    balls_bowled: ballsBowled,
    striker_id: currentStriker.id,
    non_striker_id: currentNonStriker.id,
    current_bowler_id: bowler.id,
    last_bowler_id: bowler.id,
    bowler_overs: bowlerOvers,
    free_hit: freeHit,
    last_over_balls: lastOverBalls,
    commentary_log: commentary,
    stickerKeys,
    tactics_used: { batting_intent: mods.batKey, bowling_plan: mods.bowlKey }
  };
}

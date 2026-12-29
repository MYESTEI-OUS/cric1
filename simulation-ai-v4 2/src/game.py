"""Cricket match engine: ball-by-ball outcome simulation."""

import random

OUTCOMES = ("wicket", "dot", "one", "two", "four", "six")
OUTCOME_RUNS = {"wicket": 0, "dot": 0, "one": 1, "two": 2, "four": 4, "six": 6}

# Multipliers applied to the base outcome weights.
BATTING_STYLES = {
    "aggressive": {"label": "Aggressive", "mods": {"wicket": 1.25, "dot": 0.8, "one": 0.9, "two": 1.0, "four": 1.35, "six": 1.4}},
    "defensive": {"label": "Defensive", "mods": {"wicket": 0.6, "dot": 1.35, "one": 1.0, "two": 0.9, "four": 0.6, "six": 0.4}},
    "ultra": {"label": "Ultra aggressive", "mods": {"wicket": 1.7, "dot": 0.7, "one": 0.7, "two": 0.9, "four": 1.6, "six": 2.2}},
    "gaps": {"label": "Hit gaps", "mods": {"wicket": 0.9, "dot": 0.8, "one": 1.2, "two": 1.4, "four": 1.3, "six": 0.6}},
    "rotate": {"label": "Rotate strike", "mods": {"wicket": 0.8, "dot": 0.7, "one": 1.6, "two": 1.3, "four": 0.7, "six": 0.5}},
}
BOWLING_STYLES = {
    "aggressive": {"label": "Aggressive", "mods": {"wicket": 1.4, "dot": 1.0, "one": 0.9, "two": 0.9, "four": 1.15, "six": 1.1}},
    "defensive": {"label": "Defensive", "mods": {"wicket": 0.7, "dot": 1.3, "one": 1.1, "two": 0.9, "four": 0.8, "six": 0.7}},
    "variation": {"label": "Variation", "mods": {"wicket": 1.15, "dot": 1.15, "one": 1.0, "two": 1.0, "four": 0.95, "six": 0.95}},
    "knuckle": {"label": "Knuckle ball", "mods": {"wicket": 1.2, "dot": 1.25, "one": 1.0, "two": 0.95, "four": 0.9, "six": 0.85}},
}
MAX_OVERS = 50
BASE_WEIGHTS = {"wicket": 0.05, "dot": 0.30, "one": 0.30, "two": 0.07, "four": 0.15, "six": 0.07}


# How strongly the batter-vs-bowler rating gap shifts each outcome's weight.
# A positive gap (batter rated higher than the bowler) means fewer wickets and
# dots and more boundaries; a negative gap does the opposite.
RATING_FACTORS = {"wicket": -0.6, "dot": -0.2, "one": 0.0, "two": 0.1, "four": 0.45, "six": 0.55}


def rating_modifiers(batter_rating: int, bowler_rating: int) -> dict:
    """Outcome multipliers from the batter's batting and the bowler's bowling rating."""
    gap = max(-1.0, min(1.0, (batter_rating - bowler_rating) / 100))
    return {
        outcome: max(0.4, 1.0 + factor * gap)
        for outcome, factor in RATING_FACTORS.items()
    }


# The base weights describe T20 cricket. Longer matches (more than 20 overs, i.e. 50-over
# ODIs) are paced differently: fewer wickets and boundaries per ball, more singles and dots.
LONG_FORMAT_MODIFIERS = {"wicket": 0.5, "dot": 1.25, "one": 1.2, "two": 1.0, "four": 0.62, "six": 0.32}


def format_modifiers(overs_limit: int) -> dict:
    """Outcome multipliers for the match length (T20-style by default)."""
    return LONG_FORMAT_MODIFIERS if overs_limit > 20 else {}


def format_overs(balls: int) -> str:
    return f"{balls // 6}.{balls % 6}"


def create_match(overs_limit: int, max_wickets: int = 10) -> dict:
    if isinstance(overs_limit, bool) or not isinstance(overs_limit, int) or not 1 <= overs_limit <= MAX_OVERS:
        raise ValueError(f"Overs must be a whole number from 1 to {MAX_OVERS}.")
    match = {"overs_limit": overs_limit, "balls": 0, "score": 0, "wickets": 0}
    if max_wickets != 10:
        # Only stored when it differs (a Super Over ends after 2 wickets).
        match["max_wickets"] = max_wickets
    return match


def is_match_over(match: dict) -> bool:
    return (
        match["wickets"] >= match.get("max_wickets", 10)
        or match["balls"] >= match["overs_limit"] * 6
    )


# ---------------------------------------------------------------------------
# Dismissals, extras and fielding
# ---------------------------------------------------------------------------
DISMISSAL_WEIGHTS = {"caught": 0.52, "bowled": 0.20, "lbw": 0.14, "run out": 0.06, "stumped": 0.08}
EXTRA_RATES = {"wide": 0.035, "no_ball": 0.012, "bye": 0.02}


def pick_dismissal(weights: dict | None = None, has_keeper: bool = True, rng=random.random) -> str:
    """How a wicket fell. Stumpings need a wicketkeeper in the fielding XI."""
    weights = dict(weights or DISMISSAL_WEIGHTS)
    if not has_keeper and "stumped" in weights:
        weights["caught"] = weights.get("caught", 0) + weights.pop("stumped")
    total = sum(weights.values())
    roll = rng() * total
    cumulative = 0.0
    last = next(iter(weights))
    for kind, weight in weights.items():
        cumulative += weight
        last = kind
        if roll < cumulative:
            return kind
    return last


def roll_extra(rates: dict | None = None, rng=random.random) -> str | None:
    """Return "wide", "no_ball", "bye" or None for a normal delivery."""
    rates = rates or EXTRA_RATES
    roll = rng()
    cumulative = 0.0
    for kind in ("wide", "no_ball", "bye"):
        cumulative += rates.get(kind, 0.0)
        if roll < cumulative:
            return kind
    return None


def simulate_ball(match, batting_style, bowling_style, pitch_modifiers=None, rng=random.random) -> dict:
    if batting_style not in BATTING_STYLES:
        raise ValueError(f"Unknown batting style: {batting_style}")
    if bowling_style not in BOWLING_STYLES:
        raise ValueError(f"Unknown bowling style: {bowling_style}")
    if is_match_over(match):
        raise ValueError("The innings is already over.")

    pitch_modifiers = pitch_modifiers or {}
    bat = BATTING_STYLES[batting_style]["mods"]
    bowl = BOWLING_STYLES[bowling_style]["mods"]
    length = format_modifiers(match["overs_limit"])
    weights = {
        outcome: BASE_WEIGHTS[outcome] * bat[outcome] * bowl[outcome]
        * pitch_modifiers.get(outcome, 1.0) * length.get(outcome, 1.0)
        for outcome in OUTCOMES
    }
    pick = rng() * sum(weights.values())
    outcome = OUTCOMES[-1]
    for name in OUTCOMES:  # wicket is first, so rng() == 0 always gives a wicket
        pick -= weights[name]
        if pick < 0:
            outcome = name
            break

    runs = OUTCOME_RUNS[outcome]
    match["balls"] += 1
    match["score"] += runs
    if outcome == "wicket":
        match["wickets"] += 1
    return {"outcome": outcome, "runs": runs, "over": format_overs(match["balls"])}


# ---------------------------------------------------------------------------
# Bowling types (V4). Each type changes the real outcome weights, and the effect
# depends on the pitch, the match phase and the batter's approach.
# ---------------------------------------------------------------------------
BOWLER_TYPES = {
    "pace": {"label": "Pace", "icon": "⚡"},
    "spin": {"label": "Spin", "icon": "🌀"},
    "swing": {"label": "Swing", "icon": "🎯"},
    "medium": {"label": "Medium pace", "icon": "🔥"},
}
PHASE_LABEL = {"powerplay": "Powerplay", "middle": "Middle overs", "death": "Death overs"}

_TYPE_BASE = {
    "pace": {"wicket": 1.10, "dot": 1.00, "one": 0.95, "four": 1.05, "six": 1.05},
    "spin": {"wicket": 1.05, "dot": 1.12, "one": 1.05, "four": 0.88, "six": 0.95},
    "swing": {"wicket": 1.16, "dot": 1.03, "one": 0.98, "two": 0.97, "four": 0.95, "six": 0.90},
    "medium": {"wicket": 0.92, "dot": 1.10, "one": 1.10, "four": 0.90, "six": 0.90},
}
# Pitch x bowling type.
_TYPE_PITCH = {
    "green": {
        "pace": {"wicket": 1.12}, "swing": {"wicket": 1.15}, "medium": {"wicket": 1.06},
        "spin": {"wicket": 0.85},
    },
    "spin": {
        "spin": {"wicket": 1.25, "dot": 1.10}, "pace": {"wicket": 0.90}, "swing": {"wicket": 0.85},
        "medium": {"wicket": 0.95},
    },
    "batting": {
        "pace": {"wicket": 0.90, "four": 1.05}, "swing": {"wicket": 0.90}, "spin": {"wicket": 0.92, "six": 1.05},
        "medium": {"wicket": 0.92, "four": 1.06},
    },
}
# Match phase x bowling type.
_TYPE_PHASE = {
    "powerplay": {
        "swing": {"wicket": 1.15}, "pace": {"wicket": 1.05}, "spin": {"wicket": 0.90, "four": 1.05},
    },
    "middle": {
        "spin": {"wicket": 1.10, "dot": 1.05}, "medium": {"dot": 1.05}, "swing": {"wicket": 0.90},
    },
    "death": {
        "pace": {"wicket": 1.05}, "swing": {"wicket": 0.88}, "medium": {"six": 1.12, "four": 1.08},
        "spin": {"six": 1.08},
    },
}
# Batter approach (timing) x bowling type.
_TYPE_BATTING = {
    ("aggressive", "spin"): {"wicket": 1.10, "six": 1.08},
    ("ultra", "spin"): {"wicket": 1.18, "six": 1.15},
    ("ultra", "pace"): {"wicket": 1.08, "four": 1.05},
    ("ultra", "swing"): {"wicket": 1.10},
    ("defensive", "spin"): {"dot": 1.10, "wicket": 0.92},
    ("defensive", "swing"): {"wicket": 1.05},
    ("defensive", "pace"): {"dot": 1.06},
    ("gaps", "spin"): {"one": 1.08, "two": 1.06},
    ("gaps", "medium"): {"four": 1.05},
    ("rotate", "spin"): {"one": 1.08},
    ("rotate", "pace"): {"two": 1.05},
}


def match_phase(balls: int, overs_limit: int) -> str:
    """powerplay / middle / death for the over about to be bowled (scaled to the match length)."""
    over = balls // 6 + 1
    if overs_limit > 20:
        powerplay, death = 10, 10
    else:
        powerplay = max(1, round(overs_limit * 0.3))
        death = max(1, round(overs_limit * 0.25))
    if over <= powerplay:
        return "powerplay"
    if over > overs_limit - death:
        return "death"
    return "middle"


def partnership_bonus(runs: int) -> float:
    """Settled batters score a little more easily: +1% per 20 partnership runs, up to +5%."""
    return min(0.05, (max(0, runs) // 20) * 0.01)


def bowling_type_modifiers(
    bowler_type: str | None, pitch: str | None, phase: str, batting_style: str | None,
    partnership_runs: int = 0,
) -> dict:
    """Outcome multipliers from the bowler's type, the pitch, the phase and the batter's approach."""
    result = {outcome: 1.0 for outcome in OUTCOMES}
    layers = []
    if bowler_type in _TYPE_BASE:
        layers.append(_TYPE_BASE[bowler_type])
        layers.append(_TYPE_PITCH.get(pitch or "", {}).get(bowler_type, {}))
        layers.append(_TYPE_PHASE.get(phase, {}).get(bowler_type, {}))
        layers.append(_TYPE_BATTING.get((batting_style, bowler_type), {}))
    for layer in layers:
        for outcome, factor in layer.items():
            result[outcome] *= factor
    bonus = partnership_bonus(partnership_runs)
    if bonus:
        result["four"] *= 1 + bonus
        result["six"] *= 1 + bonus
        result["wicket"] *= 1 - bonus
    return {outcome: max(0.6, min(1.6, value)) for outcome, value in result.items()}

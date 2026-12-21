import secrets
from typing import Dict, Any

BOWLING_PROFILES: Dict[str, Dict[str, float]] = {
    "pace": {"wicket_mult": 1.15, "boundary_mult": 1.10, "timing_penalty": 0.08, "hard_pitch_bonus": 0.12},
    "spin": {"wicket_mult": 1.12, "boundary_mult": 0.92, "timing_penalty": 0.06, "hard_pitch_bonus": -0.05},
    "swing": {"wicket_mult": 1.18, "boundary_mult": 0.96, "timing_penalty": 0.10, "hard_pitch_bonus": 0.04},
    "medium_pace": {"wicket_mult": 0.96, "boundary_mult": 0.90, "timing_penalty": 0.04, "hard_pitch_bonus": 0.02},
}

def flip_fair_coin() -> str:
    """Strict 50/50 CSPRNG toss; never alternates or depends on match state."""
    return "HEADS" if secrets.randbelow(2) == 0 else "TAILS"

def ensure_match_toss(match_state: Dict[str, Any], team_a: str, team_b: str) -> Dict[str, Any]:
    """Persists toss once per match so restarts/refreshes never re-roll."""
    toss = match_state.get("toss")
    if toss and toss.get("locked"):
        return toss

    result = flip_fair_coin()
    winner = team_a if secrets.randbelow(2) == 0 else team_b
    toss = {
        "call_options": ["HEADS", "TAILS"],
        "result": result,
        "winner": winner,
        "loser": team_b if winner == team_a else team_a,
        "decision": None,
        "locked": True,
    }
    match_state["toss"] = toss
    return toss

def apply_bowling_type_modifiers(base_probs: Dict[str, float], bowling_type: str, pitch: str = "hard") -> Dict[str, float]:
    profile = BOWLING_PROFILES.get((bowling_type or "medium_pace").lower(), BOWLING_PROFILES["medium_pace"])
    pitch_key = (pitch or "").lower()
    pitch_shift = profile["hard_pitch_bonus"] if "hard" in pitch_key else 0.0

    adjusted = dict(base_probs)
    adjusted["wicket"] = max(0.01, adjusted.get("wicket", 0.05) * (profile["wicket_mult"] + pitch_shift))
    adjusted["boundary"] = max(0.01, adjusted.get("boundary", 0.20) * profile["boundary_mult"])
    total = sum(adjusted.values()) or 1.0
    return {k: v / total for k, v in adjusted.items()}

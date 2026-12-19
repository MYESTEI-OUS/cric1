"""Core cricket match engine with 50-over support and compact scorecard rendering."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

ALLOWED_OVERS = (2, 5, 10, 20, 50)
ALLOWED_PITCHES = ("balanced", "batting paradise", "green seamer", "turning track")
BATTING_STYLES = ("Aggressive", "Defensive", "Ultra aggressive", "Hit gaps", "Rotate strike")
BOWLING_STYLES = ("Aggressive", "Defensive", "Variation", "Knuckle ball")

CUSTOM_EMOJIS = {
    "bat": "",      # Optional Telegram custom_emoji_id
    "ball": "",
    "wicket": "",
    "trophy": "",
    "six": "",
}


def tg_icon(key: str, fallback: str, use_custom: bool = True) -> str:
    """Return a Telegram HTML custom emoji tag if configured, else plain emoji."""
    emoji_id = CUSTOM_EMOJIS.get(key)
    if use_custom and emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback


@dataclass
class BatterState:
    name: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    out: bool = False

    @property
    def strike_rate(self) -> float:
        return (self.runs * 100.0 / self.balls) if self.balls else 0.0


@dataclass
class BowlerState:
    name: str
    balls: int = 0
    runs: int = 0
    wickets: int = 0

    @property
    def overs_str(self) -> str:
        return f"{self.balls // 6}.{self.balls % 6}"

    @property
    def economy(self) -> float:
        return (self.runs * 6.0 / self.balls) if self.balls else 0.0


@dataclass
class MatchState:
    chat_id: int
    league: str
    home_team: str
    away_team: str
    home_xi: list[str]
    away_xi: list[str]
    total_overs: int
    pitch: str = "balanced"
    innings: int = 1
    runs: int = 0
    wickets: int = 0
    balls: int = 0
    target: int | None = None
    finished: bool = False
    winner: str | None = None
    last_over_balls: list[str] = field(default_factory=list)
    scorecard_message_id: int | None = None
    batters: dict[str, BatterState] = field(default_factory=dict)
    bowlers: dict[str, BowlerState] = field(default_factory=dict)
    striker: str = ""
    non_striker: str = ""
    next_batter_idx: int = 2
    current_bowler: str = ""
    bowler_idx: int = 0

    def __post_init__(self) -> None:
        if self.total_overs not in ALLOWED_OVERS:
            raise ValueError(f"Unsupported overs: {self.total_overs}. Allowed: {ALLOWED_OVERS}")
        if self.pitch not in ALLOWED_PITCHES:
            raise ValueError(f"Unsupported pitch: {self.pitch}")
        self._init_innings()

    @property
    def max_overs_per_bowler(self) -> int:
        return max(1, self.total_overs // 5)

    @property
    def batting_team(self) -> str:
        return self.home_team if self.innings == 1 else self.away_team

    @property
    def bowling_team(self) -> str:
        return self.away_team if self.innings == 1 else self.home_team

    @property
    def batting_xi(self) -> list[str]:
        return self.home_xi if self.innings == 1 else self.away_xi

    @property
    def bowling_xi(self) -> list[str]:
        return self.away_xi if self.innings == 1 else self.home_xi

    @property
    def overs_str(self) -> str:
        return f"{self.balls // 6}.{self.balls % 6}"

    @property
    def run_rate(self) -> float:
        return (self.runs * 6.0 / self.balls) if self.balls else 0.0

    @property
    def required_run_rate(self) -> float | None:
        if self.innings != 2 or self.target is None:
            return None
        balls_left = (self.total_overs * 6) - self.balls
        runs_needed = self.target - self.runs
        if runs_needed <= 0:
            return 0.0
        if balls_left <= 0:
            return None
        return (runs_needed * 6.0) / balls_left

    def _init_innings(self) -> None:
        self.runs = 0
        self.wickets = 0
        self.balls = 0
        self.last_over_balls = []
        self.batters = {name: BatterState(name=name) for name in self.batting_xi}
        self.bowlers = {name: BowlerState(name=name) for name in self.bowling_xi}
        self.striker = self.batting_xi[0]
        self.non_striker = self.batting_xi[1]
        self.next_batter_idx = 2
        self.bowler_idx = len(self.bowling_xi) - 1
        self.current_bowler = self.bowling_xi[self.bowler_idx]

    def _rotate_bowler(self) -> None:
        max_balls = self.max_overs_per_bowler * 6
        for _ in range(len(self.bowling_xi)):
            self.bowler_idx = (self.bowler_idx - 1) % len(self.bowling_xi)
            candidate = self.bowling_xi[self.bowler_idx]
            if self.bowlers[candidate].balls < max_balls and candidate != self.current_bowler:
                self.current_bowler = candidate
                return
        for candidate in self.bowling_xi:
            if candidate != self.current_bowler:
                self.current_bowler = candidate
                return

    def bowl_ball(
        self,
        batting_style: str = "Rotate strike",
        bowling_style: str = "Variation",
        rng: random.Random | None = None,
    ) -> dict:
        """Simulate a single legal delivery. Returns dict with outcome & over_completed flag."""
        if self.finished:
            raise RuntimeError("Match is already finished")

        r = rng or random
        pitch_mod = {
            "balanced": 0.0,
            "batting paradise": 0.08,
            "green seamer": -0.05,
            "turning track": -0.04,
        }[self.pitch]

        aggression_mod = {
            "Defensive": -0.05,
            "Rotate strike": 0.0,
            "Hit gaps": 0.03,
            "Aggressive": 0.07,
            "Ultra aggressive": 0.12,
        }.get(batting_style, 0.0)

        roll = r.random() + pitch_mod + aggression_mod
        wicket_threshold = 0.07 + (0.04 if batting_style == "Ultra aggressive" else 0.0) + (0.02 if bowling_style == "Aggressive" else 0.0)

        batter = self.batters[self.striker]
        bowler = self.bowlers[self.current_bowler]

        self.balls += 1
        batter.balls += 1
        bowler.balls += 1

        if roll < wicket_threshold:
            outcome = "W"
            self.wickets += 1
            bowler.wickets += 1
            batter.out = True
            if self.next_batter_idx < len(self.batting_xi):
                self.striker = self.batting_xi[self.next_batter_idx]
                self.next_batter_idx += 1
        elif roll < 0.36:
            outcome = "0"
        elif roll < 0.66:
            outcome = "1"
            self.runs += 1
            batter.runs += 1
            bowler.runs += 1
            self.striker, self.non_striker = self.non_striker, self.striker
        elif roll < 0.80:
            outcome = "2"
            self.runs += 2
            batter.runs += 2
            bowler.runs += 2
        elif roll < 0.93:
            outcome = "4"
            self.runs += 4
            batter.runs += 4
            batter.fours += 1
            bowler.runs += 4
        else:
            outcome = "6"
            self.runs += 6
            batter.runs += 6
            batter.sixes += 1
            bowler.runs += 6

        self.last_over_balls.append(outcome)
        over_completed = (self.balls % 6 == 0)

        if over_completed:
            self.striker, self.non_striker = self.non_striker, self.striker
            self._rotate_bowler()
            if len(self.last_over_balls) > 6:
                self.last_over_balls = self.last_over_balls[-6:]

        # Check innings / match end
        innings_over = self.wickets >= 10 or self.balls >= self.total_overs * 6
        if self.innings == 1 and innings_over:
            self.target = self.runs + 1
            self.innings = 2
            self._init_innings()
        elif self.innings == 2:
            if self.target is not None and self.runs >= self.target:
                self.finished = True
                self.winner = self.away_team
            elif innings_over:
                self.finished = True
                if self.target is not None and self.runs < self.target - 1:
                    self.winner = self.home_team
                else:
                    self.winner = "Tie"

        return {
            "outcome": outcome,
            "over_completed": over_completed,
            "innings": self.innings,
            "finished": self.finished,
            "winner": self.winner,
        }

    def render_scorecard(self, use_custom_emoji: bool = True) -> str:
        """Render compact scorecard-only HTML (commentary hidden)."""
        bat_icon = tg_icon("bat", "🏏", use_custom_emoji)
        ball_icon = tg_icon("ball", "🎯", use_custom_emoji)
        trophy_icon = tg_icon("trophy", "🏆", use_custom_emoji)

        lines = [
            f"<b>{bat_icon} {self.batting_team} {self.runs}/{self.wickets} ({self.overs_str}/{self.total_overs})</b>",
            f"RR: {self.run_rate:.2f} | Pitch: {self.pitch.title()}",
        ]
        if self.innings == 2 and self.target is not None:
            rrr = self.required_run_rate
            rrr_str = f"{rrr:.2f}" if rrr is not None else "-"
            runs_left = max(0, self.target - self.runs)
            balls_left = max(0, self.total_overs * 6 - self.balls)
            lines.append(f"Target: {self.target} | Need {runs_left} off {balls_left}b (RRR: {rrr_str})")

        striker_s = self.batters[self.striker]
        non_striker_s = self.batters[self.non_striker]
        bowler_s = self.bowlers[self.current_bowler]

        lines.append("")
        lines.append(f"• {striker_s.name}*: {striker_s.runs}({striker_s.balls}) SR {striker_s.strike_rate:.0f}")
        lines.append(f"• {non_striker_s.name}: {non_striker_s.runs}({non_striker_s.balls}) SR {non_striker_s.strike_rate:.0f}")
        lines.append(
            f"{ball_icon} {bowler_s.name}: {bowler_s.wickets}/{bowler_s.runs} ({bowler_s.overs_str}) Econ {bowler_s.economy:.2f}"
        )
        if self.last_over_balls:
            lines.append(f"Recent: {' '.join(self.last_over_balls)}")

        if self.finished:
            lines.append("")
            lines.append(f"<b>{trophy_icon} Result: {self.winner}</b>")

        return "\n".join(lines)

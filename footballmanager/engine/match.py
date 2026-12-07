"""Match simulation.

The simulation produces a list of `Chance` events. A frontend can replay
them as text, ASCII animation or (in future) real graphics. The engine
itself never prints anything.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .data import STAT_NAMES

GOAL_PROBABILITY = 0.5
CHANCE_THRESHOLD = 75


@dataclass
class Chance:
    side: str          # "home" or "away"
    category: str      # which stat produced the chance
    scored: bool
    lane: int          # 0..8 vertical lane on the pitch, for graphics


@dataclass
class MatchResult:
    home_goals: int = 0
    away_goals: int = 0
    chances: list[Chance] = field(default_factory=list)


def simulate_match(
    home_stats: list[int],
    away_stats: list[int],
    rng: random.Random,
) -> MatchResult:
    """Simulate a match from two 5-item stat lists.

    Stats are [energy, morale, defence, midfield, attack].
    For each stat a side gets a roll of 1-100 plus 5 per point of advantage;
    75+ gives two attacking chances. A 0-0 game is given one chance each.
    """
    result = MatchResult()

    def add(side: str, category: str) -> None:
        scored = rng.random() < GOAL_PROBABILITY
        result.chances.append(Chance(side, category, scored, rng.randint(0, 8)))
        if scored:
            if side == "home":
                result.home_goals += 1
            else:
                result.away_goals += 1

    for i, category in enumerate(STAT_NAMES):
        if rng.randint(1, 100) + (home_stats[i] - away_stats[i]) * 5 >= CHANCE_THRESHOLD:
            add("home", category)
            add("home", category)
        if rng.randint(1, 100) + (away_stats[i] - home_stats[i]) * 5 >= CHANCE_THRESHOLD:
            add("away", category)
            add("away", category)

    if not result.chances:
        add("away", "Attack")
        add("home", "Attack")
    return result

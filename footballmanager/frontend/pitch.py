"""Text-mode match highlights: a small pitch with a moving ball.

This is the one place a future graphical frontend would replace: it takes
the engine's `Chance` events and shows them.
"""
from __future__ import annotations

from ..engine import Chance
from .screen import BRIGHT, GOAL, MATCH, NORMAL, PITCH, Screen
from .terminal import Terminal

PITCH_TOP = 3
LANES = 9
GOAL_LANES = (3, 4, 5)
FRAMES = 12
BALL = (1, 4, 1)  # blue ball on the green pitch


def draw_pitch(s: Screen) -> None:
    """Green pitch with yellow lines, like the original's PAPER 4 / INK 6."""
    for row in range(PITCH_TOP - 1, PITCH_TOP + LANES + 5):
        s.put(row, 0, " " * 32, PITCH)
    s.put(PITCH_TOP - 1, 0, "+" + "-" * 30 + "+", PITCH)
    s.put(PITCH_TOP + LANES, 0, "+" + "-" * 30 + "+", PITCH)
    for lane in range(LANES):
        row = PITCH_TOP + lane
        edge = "#" if lane in GOAL_LANES else "|"
        s.put(row, 0, edge, PITCH)
        s.put(row, 31, edge, PITCH)
        s.put(row, 15, "." if lane != 4 else "O", PITCH)


def animate_chances(term: Terminal, chances: list[Chance], home: str,
                    away: str, colour: int, user_home: bool = True) -> None:
    """`colour` is the user's shirt ink (0 black / 7 white); the other
    team wears the opposite, as in the original."""
    hg = ag = 0
    home_ink = colour if user_home else 7 - colour
    inks = {"home": home_ink, "away": 7 - home_ink}
    for c in chances:
        lane = GOAL_LANES[c.lane % 3] if c.scored else c.lane
        start, end = (2, 30) if c.side == "home" else (29, 1)
        ink = (inks[c.side], 4, 1)
        for frame in range(FRAMES + 1):
            s = Screen()
            s.banner("MATCH HIGHLIGHTS", MATCH)
            draw_pitch(s)
            s.put(1, 0, f"{home[:10]} {hg}  {away[:10]} {ag}", BRIGHT)
            col = start + (end - start) * frame // FRAMES
            s.put(PITCH_TOP + lane, col - (1 if c.side == "home" else -1),
                  "@" if c.side == "home" else "&", ink)
            s.put(PITCH_TOP + lane, col, "*", BALL)
            term.draw(s)
            term.sleep(0.07)
        if c.scored:
            if c.side == "home":
                hg += 1
            else:
                ag += 1
            text, style = "GOAL!!!", GOAL
            term.beep()
        elif lane in GOAL_LANES:
            text, style = "SAVED!", NORMAL
        else:
            text, style = "NO GOAL!", NORMAL
        s.put(1, 0, " " * 32)
        s.put(1, 0, f"{home[:10]} {hg}  {away[:10]} {ag}", BRIGHT)
        s.put(PITCH_TOP + LANES + 2, 0, text.center(32), style)
        term.draw(s)
        term.sleep(0.9)

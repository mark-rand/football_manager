"""A fixed 32 x 24 character screen, like the ZX Spectrum's.

The UI draws into a `Screen`; a separate renderer (see terminal.py) turns it
into output. A future graphical frontend can read the same grid of cells.
"""
from __future__ import annotations

WIDTH = 32
HEIGHT = 24
CONTENT_ROWS = 22   # rows 0-21 for content, 22 for messages, 23 for input
MESSAGE_ROW = 22
INPUT_ROW = 23

# A style is (ink, paper, bright) using Spectrum colour numbers:
# 0 black, 1 blue, 2 red, 3 magenta, 4 green, 5 cyan, 6 yellow, 7 white.
Style = tuple[int, int, int]
NORMAL: Style = (0, 7, 0)      # INK 0: PAPER 7
BRIGHT: Style = (0, 7, 1)
HEADER: Style = (0, 6, 1)      # yellow bar used for headings and prompts
INVERSE: Style = (7, 1, 1)     # white on blue, league table heading
SCORE: Style = (2, 7, 1)       # red "FINAL SCORE" / alerts
MATCH: Style = (7, 3, 1)       # magenta "MATCH HIGHLIGHTS"
PITCH: Style = (6, 4, 1)       # yellow lines on green
GOAL: Style = (6, 2, 1)        # yellow on red when a goal is scored
WIN: Style = (1, 6, 1)         # cup winners


class Screen:
    def __init__(self) -> None:
        self.cells: list[list[tuple[str, Style]]] = []
        self.row = 0
        self.clear()

    def clear(self) -> None:
        self.cells = [[(" ", NORMAL)] * WIDTH for _ in range(HEIGHT)]
        self.row = 0

    # ---- absolute drawing -----------------------------------------------
    def put(self, row: int, col: int, text: str, attr: Style = NORMAL) -> None:
        """Write text at a position, clipping at the screen edge."""
        if not 0 <= row < HEIGHT:
            return
        for i, ch in enumerate(text):
            c = col + i
            if 0 <= c < WIDTH:
                self.cells[row][c] = (ch, attr)

    def fill_row(self, row: int, attr: Style) -> None:
        self.cells[row] = [(ch, attr) for ch, _ in self.cells[row]]

    # ---- flowing text -----------------------------------------------------
    def print(self, text: str = "", attr: Style = NORMAL, col: int = 0) -> None:
        """Print text at the cursor, word-wrapped to the screen width."""
        for line in wrap(text, WIDTH - col):
            if self.row >= CONTENT_ROWS:
                return
            if attr != NORMAL:
                self.put(self.row, 0, " " * WIDTH, attr)
            self.put(self.row, col, line, attr)
            self.row += 1

    def columns(self, *parts: tuple[int, str], attr: Style = NORMAL) -> None:
        """Print one row from (column, text) parts."""
        if self.row >= CONTENT_ROWS:
            return
        if attr != NORMAL:
            self.put(self.row, 0, " " * WIDTH, attr)
        for col, text in parts:
            self.put(self.row, col, text, attr)
        self.row += 1

    def banner(self, text: str, attr: Style = HEADER) -> None:
        self.print(text.center(WIDTH)[:WIDTH], attr)

    def blank(self, count: int = 1) -> None:
        self.row = min(self.row + count, CONTENT_ROWS)

    def message(self, text: str, attr: int = BRIGHT) -> None:
        self.put(MESSAGE_ROW, 0, " " * WIDTH)
        self.put(MESSAGE_ROW, 0, text[:WIDTH], attr)

    # ---- reading back (tests and alternative frontends) ------------------------
    def lines(self) -> list[str]:
        return ["".join(ch for ch, _ in row) for row in self.cells]


def wrap(text: str, width: int = WIDTH) -> list[str]:
    """Word wrap; blank text yields one empty line."""
    out: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            while len(word) > width:
                if line:
                    out.append(line)
                    line = ""
                out.append(word[:width])
                word = word[width:]
            if not line:
                line = word
            elif len(line) + 1 + len(word) <= width:
                line += " " + word
            else:
                out.append(line)
                line = word
        out.append(line)
    return out

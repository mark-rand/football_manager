"""Terminal output/input for a Screen. Swap this class for another
renderer (e.g. pygame) to show graphics instead."""
from __future__ import annotations

import shutil
import sys
import time
from typing import Callable, Optional, TextIO

from .screen import HEADER, HEIGHT, INPUT_ROW, Screen, Style, WIDTH

CLEAR = "\x1b[2J\x1b[H"
RESET = "\x1b[0m"
BORDER = "\x1b[0;47m"  # Spectrum BORDER 7: white all round
FILL_LINE = "\x1b[K"  # erase to end of line using the current background
ANSI = [0, 4, 1, 5, 2, 6, 3, 7]  # Spectrum colour -> ANSI colour


class Terminal:
    def __init__(
        self,
        out: Optional[TextIO] = None,
        read: Optional[Callable[[str], str]] = None,
        colour: bool = True,
        fast: bool = False,
        sound: bool = False,
        center: bool = False,
    ) -> None:
        self.out = out or sys.stdout
        self.read = read or input
        self.colour = colour
        self.fast = fast
        self.sound = sound
        self.center = center

    def _style(self, attr: Style) -> str:
        if not self.colour:
            return ""
        ink, paper, bright = attr
        # Spectrum colour order differs from ANSI's (blue/red, magenta/green...)
        ink, paper = ANSI[ink], ANSI[paper]
        if bright and ink:
            ink_code = 90 + ink
        else:
            ink_code = 30 + ink
        paper_code = (100 if bright else 40) + paper
        return f"\x1b[0;{ink_code};{paper_code}m"

    def _row_text(self, screen: Screen, row: int) -> str:
        if not self.colour:
            return "".join(ch for ch, _ in screen.cells[row])
        text, current = "", None
        for ch, attr in screen.cells[row]:
            if attr != current:
                text += self._style(attr)
                current = attr
            text += ch
        return text + RESET

    def _margins(self) -> tuple[int, int]:
        """(left, top) padding that centres the 32 x 24 screen."""
        if not self.center:
            return 0, 0
        size = shutil.get_terminal_size()
        top = max(0, (size.lines - HEIGHT) // 2) if self.colour else 0
        return max(0, (size.columns - WIDTH) // 2), top

    def draw(self, screen: Screen) -> None:
        left, top = self._margins()
        pad = " " * left
        if self.colour:
            self.out.write(BORDER + CLEAR)
        else:
            self.out.write(pad + "-" * WIDTH + "\n")
        self.out.write("\n" * top)
        for row in range(INPUT_ROW):
            if self.colour:
                self.out.write(BORDER + pad + self._row_text(screen, row)
                               + BORDER + FILL_LINE + RESET + "\n")
            else:
                self.out.write(pad + self._row_text(screen, row) + "\n")
        self.out.flush()

    def ask(self, screen: Screen, prompt: str) -> str:
        """Show the screen, then read a line on the bottom row."""
        self.draw(screen)
        pad = " " * self._margins()[0]
        prompt = prompt[: WIDTH - 1]
        if not self.colour:
            return self.read(pad + prompt).strip()
        # Paint the whole 32-wide input bar, then step back so typing
        # appears right after the prompt on the bar.
        bar = (BORDER + pad + self._style(HEADER) + prompt.ljust(WIDTH)
               + f"\x1b[{WIDTH - len(prompt)}D")
        try:
            return self.read(bar).strip()
        finally:
            self.out.write(RESET)

    def close(self) -> None:
        """Give the terminal its normal colours back."""
        if self.colour:
            self.out.write(RESET + CLEAR)
            self.out.flush()

    def pause(self, screen: Screen, prompt: str = "Hit ENTER to continue") -> None:
        self.ask(screen, prompt)

    def sleep(self, seconds: float) -> None:
        if not self.fast:
            time.sleep(seconds)

    def beep(self) -> None:
        """Terminal bell; silent unless sound was turned on."""
        if self.sound:
            self.out.write("\a")
            self.out.flush()

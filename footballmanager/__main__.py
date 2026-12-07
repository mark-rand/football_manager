import argparse
import random
import sys

from .engine import Game
from .frontend.terminal import Terminal
from .frontend.ui import DEFAULT_SAVE, App


def main() -> None:
    parser = argparse.ArgumentParser(description="Football Manager (1982)")
    parser.add_argument("--fast", action="store_true",
                        help="skip match animation delays")
    parser.add_argument("--plain", action="store_true",
                        help="no ANSI colour / screen clearing")
    parser.add_argument("--sound", action="store_true",
                        help="beep on goals (quiet by default)")
    parser.add_argument("--no-center", action="store_true",
                        help="left-align instead of centring the screen")
    parser.add_argument("--save", default=DEFAULT_SAVE, help="save file path")
    args = parser.parse_args()
    term = Terminal(colour=not args.plain and sys.stdout.isatty(),
                    fast=args.fast, sound=args.sound,
                    center=not args.no_center)
    App(term, save_path=args.save).run()


if __name__ == "__main__":
    main()

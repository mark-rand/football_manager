"""The text frontend: every screen of the game, drawn on a 32x24 Screen."""
from __future__ import annotations

import json
import os
from typing import Optional

from ..engine import Fixture, Game, GameError, Outcome
from ..engine.data import (
    AVAILABLE, INJURED, LEVEL_NAMES, MAX_SQUAD, OUT, PICKED, POSITION_CODES,
    POSITION_NAMES, STAT_NAMES, STATUS_CHARS, TEAM_NAMES, TEAM_SIZE,
    TEAMS_PER_DIVISION,
)
from .pitch import animate_chances
from .screen import (BRIGHT, GOAL, HEADER, INVERSE, NORMAL, SCORE, WIN,
                     Screen)
from .terminal import Terminal

POUND = "£"
DEFAULT_SAVE = os.path.join(os.path.expanduser("~"), ".footballmanager.json")


def money(amount: int) -> str:
    return f"{POUND}{amount:,}"


class Quit(Exception):
    pass


class App:
    def __init__(self, term: Terminal, game: Optional[Game] = None,
                 save_path: str = DEFAULT_SAVE) -> None:
        self.term = term
        self.game = game
        self.save_path = save_path

    # ---- small helpers -------------------------------------------------------
    def screen(self, title: Optional[str] = None) -> Screen:
        s = Screen()
        if title:
            s.banner(title)
        return s

    def wait(self, s: Screen) -> None:
        self.term.pause(s)

    def ask(self, s: Screen, prompt: str) -> str:
        return self.term.ask(s, prompt)

    def ask_number(self, s: Screen, prompt: str) -> Optional[int]:
        text = self.ask(s, prompt).replace(",", "")
        return int(text) if text.isdigit() else None

    def yes(self, s: Screen, prompt: str) -> bool:
        return self.ask(s, prompt + " (y/n)").lower() in ("y", "yes")

    def notice(self, text: str, title: Optional[str] = None) -> None:
        s = self.screen(title)
        s.blank()
        s.print(text)
        self.wait(s)

    # ---- start up --------------------------------------------------------------
    def run(self) -> None:
        try:
            if self.game is None:
                self.game = self.start_screen()
            while True:
                self.main_menu()
                self.play_week()
        except (Quit, EOFError, KeyboardInterrupt):
            self.term.close()
            self.term.out.write("Goodbye!\n")

    def start_screen(self) -> Game:
        while True:
            s = self.screen()
            s.blank(2)
            s.banner("FOOTBALL MANAGER")
            s.blank()
            s.print("Original Spectrum game by K. J. Toms, 1982", col=0)
            s.blank()
            s.print("N - New game")
            if os.path.exists(self.save_path):
                s.print("L - Load saved game")
            s.print("Q - Quit")
            choice = self.ask(s, "Choose:").lower()
            if choice == "q":
                raise Quit
            if choice == "l" and os.path.exists(self.save_path):
                game = self.load()
                if game:
                    return game
            if choice == "n":
                return self.new_game()

    def new_game(self) -> Game:
        name = ""
        while not name or len(name) > 20:
            s = self.screen()
            s.print("Type your name (max 20 chars)")
            name = self.ask(s, "Name:")
            if len(name) > 20:
                s.message("Name is too long!")
        team = self.choose_team()
        level = self.choose_level()
        colour = None
        while colour not in (0, 7):
            s = self.screen()
            s.print("Enter your team colours (0 = Black or 7 = White)")
            colour = self.ask_number(s, "Colours (0/7):")
        return Game.new(name, team, level, colour)

    def choose_team(self) -> int:
        page = 0
        while True:
            s = self.screen("CHOOSE TEAM TO MANAGE")
            s.columns((0, "NO."), (4, "NAME"), (20, f"DIVISION {page + 1}"))
            base = page * TEAMS_PER_DIVISION
            for i in range(base, base + TEAMS_PER_DIVISION):
                s.columns((0, str(i + 1)), (4, TEAM_NAMES[i]))
            s.print("Type team number or 99 for more")
            n = self.ask_number(s, "Team no.:")
            if n == 99:
                page = (page + 1) % 4
            elif n is not None and base < n <= base + TEAMS_PER_DIVISION:
                return n - 1

    def choose_level(self) -> int:
        while True:
            s = self.screen("SKILL LEVEL")
            for i, name in enumerate(LEVEL_NAMES, 1):
                s.columns((0, str(i)), (4, name))
            s.blank()
            n = self.ask_number(s, "Your level (1-7):")
            if n is not None and 1 <= n <= 7:
                return n
            s.message("1 TO 7 please!")

    # ---- main menu ---------------------------------------------------------------
    def main_menu(self) -> None:
        g = self.game
        actions = {
            "a": self.squad_screen, "s": self.status_screen,
            "l": self.loan_screen, "p": self.repay_screen,
            "v": self.level_screen, "n": self.rename_screen,
            "k": self.save_screen,
        }
        while True:
            s = self.screen("FOOTBALL MANAGER")
            s.print(f"{g.manager}", BRIGHT)
            s.print(f"{g.teams[g.user_team]}  Div {g.division}")
            s.print(f"Cash {money(g.money)}")
            s.blank()
            for key, text in [
                ("C", "Continue to next match"),
                ("A", "Sell / list your players"),
                ("S", "Print score etc"),
                ("L", "Obtain a loan"),
                ("P", "Pay off loan"),
                ("V", "Change your skill level"),
                ("N", "Change team/player names"),
                ("K", "Save game"),
                ("Q", "Quit"),
            ]:
                s.columns((2, key), (5, "- " + text))
            choice = self.ask(s, "Choose:").lower()
            if choice in ("c", "99", ""):
                return
            if choice == "q":
                raise Quit
            if choice in actions:
                actions[choice]()

    # ---- squad -----------------------------------------------------------------
    def squad_rows(self, s: Screen) -> list[int]:
        g = self.game
        s.columns((0, "  NAME     NO SK EN   VALUE S"), attr=HEADER)
        rows = g.squad_indices()
        for i in rows:
            p = g.players[i]
            s.columns(
                (0, POSITION_CODES[g.position_of(i)]),
                (2, p.name), (11, f"{i + 1:>2}"), (14, f"{p.rating:>2}"),
                (17, f"{p.energy:>2}"), (20, f"{POUND}{p.value:>7,}"[:9]),
                (31, STATUS_CHARS[p.status]))
        return rows

    def squad_screen(self) -> None:
        g = self.game
        while True:
            s = self.screen("p = picked, i = injured")
            self.squad_rows(s)
            s.print(f"Squad {len(g.squad_indices())}/{MAX_SQUAD}")
            n = self.ask_number(s, "Sell player no. (0=back):")
            if not n:
                return
            self.sell(n - 1)

    def sell(self, index: int) -> None:
        g = self.game
        try:
            offer = g.sale_offer(index)
        except GameError as e:
            return self.notice(str(e))
        s = self.screen()
        s.print(f"{offer.buyer} have offered {money(offer.offer)} for "
                f"{g.players[index].name}.")
        s.print(f"He is worth {money(offer.value)}")
        if self.yes(s, "Accept?"):
            g.accept_sale(offer)
            self.notice(f"{g.players[index].name} has been sold")
        else:
            g.reject_sale(offer)

    # ---- finance / info ------------------------------------------------------------
    def money_lines(self, s: Screen) -> None:
        g = self.game
        s.print(f"You've {money(g.money)}")
        s.print(f"You owe {money(g.loan)}")

    def loan_screen(self) -> None:
        g = self.game
        s = self.screen("LOAN")
        self.money_lines(s)
        s.print(f"Credit limit {money(g.credit_limit)}")
        s.blank()
        n = self.ask_number(s, "Loan amount (0=back):")
        if not n:
            return
        try:
            g.take_loan(n)
        except GameError as e:
            return self.notice(str(e))
        s = self.screen("LOAN")
        self.money_lines(s)
        self.wait(s)

    def repay_screen(self) -> None:
        g = self.game
        s = self.screen("PAY OFF LOAN")
        self.money_lines(s)
        s.blank()
        n = self.ask_number(s, "Amount (0=back):")
        if not n:
            return
        try:
            g.repay_loan(n)
        except GameError as e:
            return self.notice(str(e))
        s = self.screen("PAY OFF LOAN")
        self.money_lines(s)
        self.wait(s)

    def status_screen(self) -> None:
        g = self.game
        s = self.screen("MANAGER")
        s.print(g.teams[g.user_team])
        s.print(f"Colours = {'Black' if g.colour == 0 else 'White'}")
        s.blank()
        s.print(f"Manager : {g.manager}")
        s.print(f"Managerial Rating (Max 100) = {g.managerial_rating}")
        s.print(f"Level {g.level} {LEVEL_NAMES[g.level - 1]}")
        s.print(f"Seasons {g.seasons}")
        s.blank()
        self.money_lines(s)
        s.print(f"Morale {g.morale}")
        s.print(f"Division {g.division}  League match {g.league_match}")
        self.wait(s)

    def level_screen(self) -> None:
        self.game.level = self.choose_level()

    # ---- renaming ------------------------------------------------------------------
    def rename_screen(self) -> None:
        g = self.game
        s = self.screen("CHANGE NAMES")
        s.print("T - Change a team name")
        s.print("P - Change a player name")
        choice = self.ask(s, "Choose (T/P):").lower()
        try:
            if choice == "t":
                self.rename_team()
            elif choice == "p":
                self.rename_player()
        except GameError as e:
            self.notice(str(e))

    def rename_team(self) -> None:
        g = self.game
        page = 0
        while True:
            base = page * TEAMS_PER_DIVISION
            s = self.screen(f"DIVISION {page + 1}")
            for i in range(base, base + TEAMS_PER_DIVISION):
                s.columns((0, str(i + 1)), (4, g.teams[i]))
            n = self.ask_number(s, "Team no. 99=more 0=back:")
            if not n:
                return
            if n == 99:
                page = (page + 1) % 4
            elif base < n <= base + TEAMS_PER_DIVISION:
                s = self.screen()
                s.print(f"Present team is {g.teams[n - 1]}")
                g.rename_team(n - 1, self.ask(s, "New name (max 10):"))
                return

    def rename_player(self) -> None:
        g = self.game
        s = self.screen("PLAYERS")
        for i, p in enumerate(g.players):
            s.columns((0, str(i + 1)), (4, p.name),
                      (14, POSITION_NAMES[g.position_of(i)]))
        n = self.ask_number(s, "Player no. (0=back):")
        if n and 1 <= n <= len(g.players):
            s = self.screen()
            s.print(f"Present player is {g.players[n - 1].name}")
            g.rename_player(n - 1, self.ask(s, "New name (max 8):"))

    # ---- saving ----------------------------------------------------------------------
    def save_screen(self) -> None:
        try:
            with open(self.save_path, "w") as f:
                json.dump(self.game.to_dict(), f)
            self.notice(f"Game saved to\n{self.save_path}")
        except OSError as e:
            self.notice(f"Could not save: {e}")

    def load(self) -> Optional[Game]:
        try:
            with open(self.save_path) as f:
                return Game.from_dict(json.load(f))
        except (OSError, ValueError, TypeError) as e:
            self.notice(f"Could not load: {e}")
            return None

    # ---- a week of football ------------------------------------------------------------
    def play_week(self) -> None:
        g = self.game
        fx = g.next_fixture()
        while True:
            self.show_fixture(fx)
            g.prepare_for_match()
            self.pick_team()
            outcome = self.play_and_show(fx)
            if not outcome.replay:
                break
            s = self.screen()
            s.blank(2)
            s.banner("Replay-")
            self.wait(s)
            fx = g.replay_fixture()
        self.after_match(fx, outcome)
        self.pay_bills()
        if g.season_over():
            self.season_end()
        self.transfer_market()

    def fixture_title(self, fx: Fixture) -> str:
        g = self.game
        if fx.kind == "cup":
            return f"F.A.Cup - Round {fx.round_name}"
        return f"League Match - Div {fx.user_division}"

    def show_fixture(self, fx: Fixture) -> None:
        g = self.game
        s = self.screen(self.fixture_title(fx))
        home, away = g.teams[g.user_team], g.teams[fx.opponent]
        if not fx.user_home:
            home, away = away, home
        s.blank(3)
        s.print(f"{home} v {away}".center(32))
        s.blank(2)
        mine = fx.user_home
        s.print(f"You are playing {'at home' if mine else 'away'}.")
        if fx.kind == "league":
            s.print(f"League match no. {g.league_match}")
        self.wait(s)

    def stats_table(self, s: Screen, fx: Fixture) -> None:
        g = self.game
        mine = g.team_stats()
        s.columns((10, g.teams[g.user_team][:10]),
                  (22, g.teams[fx.opponent][:10]))
        for i, name in enumerate(STAT_NAMES):
            s.columns((0, name), (13, str(mine[i])),
                      (25, str(fx.opponent_stats[i])))

    def pick_team(self) -> None:
        g = self.game
        fx = g.fixture
        while True:
            s = self.screen("TEAM SELECTION")
            self.stats_table(s, fx)
            s.blank()
            s.print(f"PLAYERS PICKED = {len(g.picked_indices())}")
            s.blank()
            s.print("Type c to change team")
            choice = self.ask(s, "c = change, ENTER = play").lower()
            if choice != "c":
                if len(g.picked_indices()) < TEAM_SIZE:
                    s2 = self.screen()
                    s2.print(f"Only {len(g.picked_indices())} players picked!")
                    if not self.yes(s2, "Play anyway?"):
                        continue
                return
            self.change_team()

    def change_team(self) -> None:
        g = self.game
        msg = ""
        while True:
            s = self.screen("p = picked, i = injured")
            self.squad_rows(s)
            s.print(f"PICKED = {len(g.picked_indices())}")
            if msg:
                s.message(msg)
            n = self.ask_number(s, "Player no. (0=done):")
            if not n:
                return
            msg = ""
            try:
                if not 1 <= n <= len(g.players):
                    raise GameError("Player no. out of range")
                if g.players[n - 1].status == PICKED:
                    g.unpick(n - 1)
                else:
                    g.pick(n - 1)
            except GameError as e:
                msg = str(e)

    def play_and_show(self, fx: Fixture) -> Outcome:
        g = self.game
        outcome = g.play_match()
        home_name = g.teams[g.user_team if fx.user_home else fx.opponent]
        away_name = g.teams[fx.opponent if fx.user_home else g.user_team]
        hg = outcome.result.home_goals
        ag = outcome.result.away_goals
        animate_chances(self.term, outcome.result.chances, home_name,
                        away_name, g.colour, fx.user_home)
        s = self.screen()
        s.blank(2)
        s.banner("**** FINAL SCORE ****", SCORE)
        s.blank()
        s.columns((0, home_name[:12]), (14, str(hg)))
        s.columns((0, away_name[:12]), (14, str(ag)))
        s.blank()
        s.print(f"Gate receipts {money(outcome.gate)}")
        self.wait(s)
        return outcome

    def after_match(self, fx: Fixture, outcome: Outcome) -> None:
        g = self.game
        if fx.kind == "cup":
            s = self.screen()
            s.blank(2)
            if outcome.cup_out:
                s.banner("You're out of the Cup")
            elif outcome.cup_won:
                s.banner("YOU'VE WON THE F.A. CUP!", WIN)
            else:
                s.print("You are through to the next round!")
            self.wait(s)
            return
        s = self.screen("OTHER MATCHES")
        for a, ga, b, gb in outcome.other_results:
            s.columns((0, a[:11]), (11, str(ga)), (16, b[:11]), (28, str(gb)))
        self.wait(s)
        self.table_screen()

    def table_screen(self) -> None:
        g = self.game
        s = self.screen()
        s.columns((0, "TEAM"), (14, "F"), (19, "A"), (25, "PTS"),
                  attr=INVERSE)
        for pos, (name, f, a, pts) in enumerate(g.league_table(), 1):
            mine = name == g.teams[g.user_team]
            s.columns((0, name[:12]), (14, str(f)), (19, str(a)),
                      (26, str(pts)), attr=BRIGHT if mine else NORMAL)
        s.print(f"Division {g.division}  Match {g.league_match}")
        self.wait(s)

    def pay_bills(self) -> None:
        g = self.game
        b = g.weekly_bills()
        s = self.screen("WEEKLY BILLS")
        s.blank()
        s.print(f"Wage bill    {money(b.wages)}")
        s.print(f"Ground rent  {money(b.rent)}")
        s.print(f"Loan interest {money(b.interest)}")
        s.blank()
        s.print(f"Weekly balance {money(b.balance)}")
        if b.loan_increased:
            s.blank()
            s.print("LOAN INCREASED TO PAY BILLS", SCORE)
        if b.sacked:
            s.blank()
            s.print(f"YOU OWE OVER {money(g.credit_limit)}. "
                    "YOU'VE BEEN SACKED BY THE CLUB!", SCORE)
            self.wait(s)
            raise Quit
        self.wait(s)

    def season_end(self) -> None:
        g = self.game
        s = self.screen("End of Season")
        s.blank()
        self.wait(s)
        self.table_screen()
        report = g.end_season()
        s = self.screen()
        s.print(f"League position {report.league_position}")
        s.print(f"Success bonus {money(report.bonus)}")
        s.blank()
        for line in report.lines:
            s.print(line)
        s.blank()
        s.banner("New Season")
        s.print(f"Division {report.new_division}")
        self.wait(s)

    def transfer_market(self) -> None:
        g = self.game
        index = g.next_transfer_candidate()
        if index is None:
            return
        while True:
            s = self.screen("Transfer Market")
            if not g.can_buy():
                s.print(f"You cannot buy a player because you have "
                        f"{MAX_SQUAD} in your squad - the maximum "
                        "allowed under F.A. rules.")
                self.wait(s)
                return
            self.money_lines(s)
            s.columns((0, "  NAME     NO SK EN   VALUE"), attr=HEADER)
            p = g.players[index]
            s.columns((0, POSITION_CODES[g.position_of(index)]),
                      (2, p.name), (11, f"{index + 1:>2}"),
                      (14, f"{p.rating:>2}"), (17, f"{p.energy:>2}"),
                      (20, f"{POUND}{p.value:>7,}"[:9]))
            s.blank()
            n = self.ask_number(s, "Your bid (0=pass):")
            if not n:
                return
            try:
                ok = g.bid(index, n)
            except GameError as e:
                self.notice(str(e))
                continue
            if ok:
                self.notice(f"{p.name} has joined your team")
                return
            self.notice("YOUR BID IS REFUSED")

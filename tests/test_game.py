import io
import random

import pytest

from footballmanager.engine import Game, GameError
from footballmanager.engine.data import PICKED
from footballmanager.frontend.screen import HEIGHT, WIDTH, Screen
from footballmanager.frontend.terminal import Terminal
from footballmanager.frontend.ui import App


def new_game(seed=1):
    return Game.new("Tester", 5, 3, 0, random.Random(seed))


def play_week(g):
    g.next_fixture()
    g.prepare_for_match()
    outcome = g.play_match()
    while outcome.replay:
        g.replay_fixture()
        g.prepare_for_match()
        outcome = g.play_match()
    g.weekly_bills()
    return outcome


def test_new_game_starts_bottom_division_with_eleven_picked():
    g = new_game()
    assert g.division == 4
    assert len(g.picked_indices()) == 11
    assert g.teams[g.user_team] == "Ipswich"


def test_pick_limits():
    g = new_game()
    spare = next(i for i in g.squad_indices() if g.players[i].status != PICKED)
    with pytest.raises(GameError):
        g.pick(spare)


def test_loan_limited_by_credit():
    g = new_game()
    g.take_loan(g.credit_limit)
    with pytest.raises(GameError):
        g.take_loan(1)


def test_season_cycle_and_table_is_consistent():
    g = new_game()
    for _ in range(80):
        if g.season_over():
            g.end_season()
            assert g.league_match == 0
            break
        play_week(g)
    else:
        pytest.fail("season never ended")
    assert sorted(g.order) == list(range(16))


def test_save_round_trip():
    g = new_game()
    play_week(g)
    h = Game.from_dict(g.to_dict())
    assert h.to_dict() == g.to_dict()


def test_screen_wraps_and_clips_to_32x24():
    s = Screen()
    s.print("word " * 40)
    s.put(0, 30, "overflow")
    lines = s.lines()
    assert len(lines) == HEIGHT and all(len(l) == WIDTH for l in lines)


def test_frontend_plays_a_week_without_crashing():
    script = iter(["n", "Bob", "1", "3", "0"] + [""] * 12 + ["0", "", "q"])
    out = io.StringIO()
    term = Terminal(out=out, read=lambda p: next(script, "q"),
                    colour=False, fast=True)
    App(term, save_path="/nonexistent/x").run()
    assert "FINAL SCORE" in out.getvalue()
    assert all(len(l) <= WIDTH for l in out.getvalue().splitlines()
               if not l.startswith("Goodbye"))


def test_starting_money():
    assert new_game().money == 100_000


def test_quiet_by_default_and_beeps_with_sound():
    quiet, loud = io.StringIO(), io.StringIO()
    Terminal(out=quiet).beep()
    Terminal(out=loud, sound=True).beep()
    assert "\a" not in quiet.getvalue() and "\a" in loud.getvalue()

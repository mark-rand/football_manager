"""Football Manager game rules and state. No input/output happens here."""
from __future__ import annotations

import random
from dataclasses import dataclass, field, asdict
from typing import Optional

from .data import (
    AVAILABLE, CREDIT_PER_DIVISION_FACTOR, INJURED, LEAGUE_OPPONENTS,
    MAX_SQUAD, OUT, PICKED, PLAYER_NAMES, PLAYERS_PER_POSITION, SQUAD_POOL,
    TEAM_NAMES, TEAM_SIZE, TEAMS_PER_DIVISION,
)
from .match import MatchResult, simulate_match


STARTING_MONEY = 100_000


class GameError(Exception):
    """A rule was broken; the message is suitable to show the player."""


@dataclass
class Player:
    name: str
    rating: int = 1
    value: int = 0
    energy: int = 10
    status: int = OUT


@dataclass
class Fixture:
    kind: str                  # "league" or "cup"
    opponent: int              # index into Game.teams
    user_home: bool
    opponent_stats: list[int]  # energy, morale, defence, midfield, attack
    gate: int
    cup_round: int = 0
    user_division: int = 0
    opponent_division: int = 0
    is_replay: bool = False

    @property
    def round_name(self) -> str:
        if self.cup_round == 7:
            return "Semi-Final"
        if self.cup_round == 8:
            return "Final"
        return str(self.cup_round)


@dataclass
class SaleOffer:
    player: int
    buyer: str
    offer: int
    value: int


@dataclass
class Outcome:
    """What happened after a match was played."""
    result: MatchResult
    user_goals: int
    opponent_goals: int
    gate: int
    replay: bool = False
    cup_out: bool = False
    cup_won: bool = False
    cup_through: bool = False
    other_results: list[tuple[str, int, str, int]] = field(default_factory=list)

    @property
    def won(self) -> bool:
        return self.user_goals > self.opponent_goals

    @property
    def lost(self) -> bool:
        return self.user_goals < self.opponent_goals


@dataclass
class Bills:
    wages: int
    rent: int
    interest: int
    balance: int
    loan_increased: bool
    sacked: bool


@dataclass
class SeasonReport:
    bonus: int
    league_position: int
    lines: list[str]
    new_division: int


def clamp(value: float, low: int = 1, high: int = 20) -> int:
    return max(low, min(high, int(value)))


class Game:
    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()
        self.manager = ""
        self.level = 3
        self.colour = 0                       # 0 black / 7 white
        self.teams = list(TEAM_NAMES)
        self.player_names = list(PLAYER_NAMES)
        self.user_team = 0                    # index into teams
        self.players: list[Player] = []
        self.money = STARTING_MONEY
        self.loan = 0
        self.last_balance_base = 0
        self.morale = 10
        self.rating_points = 0                # "s" in the original
        self.seasons = 0
        # season state
        self.gate_base = 0
        self.rent = 0
        self.league_match = 0
        self.cup_round = 0
        self.cup_over = False
        self.match_counter = 1
        self.home_flag = 2
        self.points = [0] * TEAMS_PER_DIVISION
        self.goals_for = [0] * TEAMS_PER_DIVISION
        self.goals_against = [0] * TEAMS_PER_DIVISION
        self.order = list(range(TEAMS_PER_DIVISION))  # table order (best first)
        self.fixture: Optional[Fixture] = None
        self.transfer_candidate: Optional[int] = None

    # ---- setup -----------------------------------------------------------
    @classmethod
    def new(cls, manager: str, team: int, level: int, colour: int,
            rng: Optional[random.Random] = None) -> "Game":
        """Start a game: `team` is chosen from any division, but you always
        begin in division 4 (as in the original)."""
        g = cls(rng)
        g.manager = manager
        g.level = level
        g.colour = colour
        g.teams[63], g.teams[team] = g.teams[team], g.teams[63]
        g.user_team = 63
        g.players = [Player(n) for n in g.player_names]
        for p in g.rng.sample(range(SQUAD_POOL), 12):
            g.players[p].status = PICKED
        # the 12th chosen player starts on the bench
        bench = [i for i, p in enumerate(g.players) if p.status == PICKED]
        g.players[bench[-1]].status = AVAILABLE
        g._start_season()
        return g

    @property
    def division(self) -> int:
        return self.user_team // TEAMS_PER_DIVISION + 1

    @property
    def league_offset(self) -> int:
        return (self.division - 1) * TEAMS_PER_DIVISION

    @property
    def scale(self) -> int:
        """Money multiplier: 4 for division 1 down to 1 for division 4."""
        return 5 - self.division

    @property
    def credit_limit(self) -> int:
        return CREDIT_PER_DIVISION_FACTOR * self.scale

    def _roll(self, n: int) -> int:
        return self.rng.randint(1, n)

    def _start_season(self) -> None:
        self.cup_over = False
        self.match_counter = 1
        self.league_match = 0
        self.cup_round = 0
        self.home_flag = 2
        self.points = [0] * TEAMS_PER_DIVISION
        self.goals_for = [0] * TEAMS_PER_DIVISION
        self.goals_against = [0] * TEAMS_PER_DIVISION
        self.order = list(range(TEAMS_PER_DIVISION))
        for p in self.players:
            p.value = 5000 * self.scale * self._roll(5)
            p.rating = p.value // (5000 * self.scale)
            p.energy = self._roll(20)
        self.morale = 10
        self.gate_base = 5000 * self.scale
        self.rent = 500 * self.scale
        self.fixture = None

    # ---- squad -----------------------------------------------------------
    @staticmethod
    def position_of(index: int) -> int:
        return index // PLAYERS_PER_POSITION

    def squad_indices(self) -> list[int]:
        return [i for i, p in enumerate(self.players) if p.status != OUT]

    def picked_indices(self) -> list[int]:
        return [i for i, p in enumerate(self.players) if p.status == PICKED]

    def pick(self, index: int) -> None:
        p = self._player(index)
        if p.status == PICKED:
            raise GameError("Already in team")
        if p.status != AVAILABLE:
            raise GameError("Player not available")
        if len(self.picked_indices()) >= TEAM_SIZE:
            raise GameError("Team is full - remove one")
        p.status = PICKED

    def unpick(self, index: int) -> None:
        p = self._player(index)
        if p.status != PICKED:
            raise GameError("Player not in team")
        p.status = AVAILABLE

    def _player(self, index: int) -> Player:
        if not 0 <= index < len(self.players):
            raise GameError("Player no. out of range")
        return self.players[index]

    def team_stats(self) -> list[int]:
        """Your five match stats from the picked eleven."""
        picked = self.picked_indices()
        energy = sum(self.players[i].energy for i in picked) // TEAM_SIZE
        stats = [energy, self.morale, 0, 0, 0]
        for i in picked:
            stats[2 + self.position_of(i)] += self.players[i].rating
        return [clamp(s) for s in stats]

    # ---- money -----------------------------------------------------------
    def take_loan(self, amount: int) -> None:
        if amount + self.loan > self.credit_limit:
            raise GameError(f"Credit limit is {self.credit_limit}")
        self.money += amount
        self.loan += amount

    def repay_loan(self, amount: int) -> None:
        if amount > self.loan:
            raise GameError("You don't owe that much!")
        if amount > self.money:
            raise GameError("You haven't enough money!")
        self.loan -= amount
        self.money -= amount

    def sale_offer(self, index: int) -> SaleOffer:
        p = self._player(index)
        if p.status == OUT:
            raise GameError("Not in your squad")
        if p.status == INJURED:
            raise GameError("He is injured - nobody wants him!")
        offer = int((self.rng.random() * 5 + 8) * p.value / 10)
        buyer = self.teams[self.rng.randrange(len(self.teams))]
        return SaleOffer(index, buyer, offer, p.value)

    def accept_sale(self, offer: SaleOffer) -> None:
        self.players[offer.player].status = OUT
        self.money += offer.offer

    def reject_sale(self, offer: SaleOffer) -> bool:
        """Refusing may upset the player (he is then unavailable).
        Returns True if he sulks."""
        if self.rng.randint(1, 3) == 1:
            return False
        self.players[offer.player].status = INJURED
        return True

    # ---- transfer market ---------------------------------------------------
    def can_buy(self) -> bool:
        return len(self.squad_indices()) < MAX_SQUAD

    def next_transfer_candidate(self) -> Optional[int]:
        if self.league_match == 0:
            return None
        pool = [i for i, p in enumerate(self.players) if p.status == OUT]
        self.transfer_candidate = self.rng.choice(pool) if pool else None
        return self.transfer_candidate

    def bid(self, index: int, amount: int) -> bool:
        """Place a bid. True if accepted, False if refused (price rises)."""
        p = self.players[index]
        if amount > self.money:
            raise GameError("You haven't enough money!")
        ratio = self._roll(10) * amount / max(p.value, 1)
        if ratio >= 5:
            p.value = p.rating * 5000 * self.scale
            self.money -= amount
            p.status = AVAILABLE
            return True
        p.value = int(p.value + p.value / 5)
        return False

    # ---- fixtures ----------------------------------------------------------
    def next_fixture(self) -> Fixture:
        """Work out and store the next match (league or cup)."""
        self.match_counter += 1
        kind = "league"
        if self.match_counter == 3:
            self.match_counter = 0
            kind = "cup"
        if self.cup_over:
            kind = "league"
        elif self.league_match >= LEAGUE_OPPONENTS:
            kind = "cup"
        if kind == "cup":
            fx = self._cup_fixture()
        else:
            fx = self._league_fixture()
        self.fixture = fx
        return fx

    def _strengths_cup(self, opp: int) -> list[int]:
        out = []
        for _ in range(5):
            raw = (self._roll(16) + self.level + self.user_team / 16
                   - (opp / 16 + 1))
            out.append(clamp(raw))
        return out

    def _cup_fixture(self) -> Fixture:
        self.cup_round += 1
        while True:
            opp = (8 - self.cup_round) * 8 + self._roll(8) - 1
            if opp != self.user_team:
                break
        home = self._roll(2) == 1
        opp_div = opp // TEAMS_PER_DIVISION + 1
        return Fixture("cup", opp, home, self._strengths_cup(opp),
                       self._cup_gate(home, opp_div),
                       self.cup_round, self.division, opp_div)

    def _cup_gate(self, home: bool, opp_div: int) -> int:
        if self.cup_round == 7:
            return 50000
        if self.cup_round == 8:
            return 100000
        return self.gate_base if home else (5 - opp_div) * 10000

    def _league_fixture(self) -> Fixture:
        self.league_match += 1
        offset = self.league_offset
        opp = self.league_match + offset - 1
        if opp == self.user_team:
            opp = offset + TEAMS_PER_DIVISION - 1
        stats = [clamp(self._roll(14) + self.level
                       + self.points[opp - offset] / self.league_match)
                 for _ in range(5)]
        self.home_flag = int(1.5 / self.home_flag) + 1
        home = self.home_flag == 1
        if home:
            gate = self.gate_base
        else:
            gate = (17 - self.table_position(opp - offset)) * self.scale * 500
        return Fixture("league", opp, home, stats, gate, 0,
                       self.division, self.division)

    def table_position(self, team_idx: int) -> int:
        """1-based league position (0 before any table exists is avoided)."""
        return self.order.index(team_idx) + 1

    def prepare_for_match(self) -> None:
        """Weekly energy recovery and random injuries (before team pick)."""
        if self.league_match == 1 and self.cup_round == 0:
            return
        for p in self.players:
            if p.status in (AVAILABLE, INJURED):
                p.energy += 10
            elif p.status == PICKED:
                p.energy -= 1
            p.energy = clamp(p.energy)
            if p.status == INJURED:
                p.status = AVAILABLE
            if p.status != OUT and self.rng.randint(1, 20) == 20:
                p.status = INJURED

    def replay_fixture(self) -> Fixture:
        fx = self.fixture
        assert fx is not None
        fx.user_home = not fx.user_home
        fx.is_replay = True
        fx.gate = self._cup_gate(fx.user_home, fx.opponent_division)
        return fx

    # ---- playing -------------------------------------------------------------
    def play_match(self) -> Outcome:
        fx = self.fixture
        assert fx is not None
        mine = self.team_stats()
        theirs = fx.opponent_stats
        if fx.user_home:
            res = simulate_match(mine, theirs, self.rng)
            ug, og = res.home_goals, res.away_goals
        else:
            res = simulate_match(theirs, mine, self.rng)
            ug, og = res.away_goals, res.home_goals
        outcome = Outcome(res, ug, og, fx.gate)
        self.money += fx.gate

        if fx.kind == "cup" and ug == og:
            outcome.replay = True
            return outcome

        if fx.kind == "league":
            self._record_league(fx, ug, og)
            outcome.other_results = self._play_other_matches(fx)
            self._sort_table()
        else:
            self._cup_result(fx, outcome)

        if ug > og:
            self.morale += (20 - self.morale) // 2
        elif ug < og:
            self.morale //= 2
        self.morale = clamp(self.morale)
        return outcome

    def _record_league(self, fx: Fixture, ug: int, og: int) -> None:
        off = self.league_offset
        me, op = self.user_team - off, fx.opponent - off
        self.goals_for[me] += ug
        self.goals_against[me] += og
        self.goals_for[op] += og
        self.goals_against[op] += ug
        if ug == og:
            self.points[me] += 1
            self.points[op] += 1
        elif ug < og:
            self.gate_base -= self.gate_base // 10
            self.gate_base = max(self.gate_base, 1000)
            self.points[op] += 3
        else:
            self.gate_base += (10000 * self.scale - self.gate_base) // 10
            self.points[me] += 3

    def _cup_result(self, fx: Fixture, outcome: Outcome) -> None:
        if outcome.lost:
            self.cup_over = True
            outcome.cup_out = True
            self.morale //= 2
        else:
            outcome.cup_through = True
            self.morale += (20 - self.morale) // 2
            if self.cup_round == 8:
                self.cup_over = True
                outcome.cup_won = True

    def _play_other_matches(self, fx: Fixture) -> list[tuple[str, int, str, int]]:
        off = self.league_offset
        busy = {self.user_team - off, fx.opponent - off}
        free = [i for i in range(TEAMS_PER_DIVISION) if i not in busy]
        self.rng.shuffle(free)
        results = []
        for a, b in zip(free[0::2], free[1::2]):
            ga = int(self.points[a] / self.league_match + self.rng.random() * 4)
            gb = int(self.points[b] / self.league_match + self.rng.random() * 4)
            results.append((self.teams[a + off], ga, self.teams[b + off], gb))
            self.goals_for[a] += ga
            self.goals_against[a] += gb
            self.goals_for[b] += gb
            self.goals_against[b] += ga
            if ga > gb:
                self.points[a] += 3
            elif ga < gb:
                self.points[b] += 3
            else:
                self.points[a] += 1
                self.points[b] += 1
        return results

    def _sort_table(self) -> None:
        self.order.sort(key=lambda t: (
            -self.points[t],
            -(self.goals_for[t] - self.goals_against[t]),
            -self.goals_for[t]))

    def league_table(self) -> list[tuple[str, int, int, int]]:
        off = self.league_offset
        return [(self.teams[t + off], self.goals_for[t],
                 self.goals_against[t], self.points[t]) for t in self.order]

    # ---- weekly bills --------------------------------------------------------
    def weekly_bills(self) -> Bills:
        wages = sum(p.rating * 100 * self.scale
                    for p in self.players if p.status != OUT)
        interest = self.loan // 100
        self.money -= wages + self.rent + interest
        balance = self.money - self.loan - self.last_balance_base
        self.last_balance_base = self.money - self.loan
        increased = False
        if self.money < 0:
            self.loan -= self.money
            self.money = 0
            increased = True
        sacked = self.loan > self.credit_limit
        return Bills(wages, self.rent, interest, balance, increased, sacked)

    @property
    def managerial_rating(self) -> int:
        if self.seasons == 0:
            return 0
        return min(100, (self.rating_points // self.seasons) * 2)

    # ---- end of season ---------------------------------------------------------
    def season_over(self) -> bool:
        return self.league_match >= LEAGUE_OPPONENTS and self.cup_over

    def end_season(self) -> SeasonReport:
        off = self.league_offset
        div = self.division
        position = self.table_position(self.user_team - off)
        r1 = 17 - position
        self.rating_points += r1 + self.cup_round * 2 * div
        bonus = r1 * 5000 * self.scale
        self.money += bonus
        self.seasons += 1
        lines: list[str] = []
        pos_of = {t: i + 1 for i, t in enumerate(self.order)}
        user_idx = self.user_team
        moves: list[tuple[int, int]] = []
        for i in range(TEAMS_PER_DIVISION):
            pos = pos_of[i]
            if pos <= 3:
                if div == 1:
                    if pos == 1:
                        lines.append(f"{self.teams[off + i]} are Champions")
                else:
                    lines.append(f"{self.teams[off + i]} promoted")
                    moves.append((off + i, off - pos))
            if div < 4 and pos >= 14:
                lines.append(f"{self.teams[off + i]} relegated")
                moves.append((off + i, div * 16 + 16 - pos))
        for a, b in moves:
            self.teams[a], self.teams[b] = self.teams[b], self.teams[a]
            if user_idx == a:
                self.user_team = b
            elif user_idx == b:
                self.user_team = a
            user_idx = self.user_team
        self._start_season()
        return SeasonReport(bonus, position, lines, self.division)

    # ---- renaming --------------------------------------------------------------
    def rename_team(self, index: int, name: str) -> None:
        self.teams[index] = _clean_name(name, 10, "team")

    def rename_player(self, index: int, name: str) -> None:
        self.players[index].name = _clean_name(name, 8, "player")

    # ---- saving ----------------------------------------------------------------
    def to_dict(self) -> dict:
        data = {k: v for k, v in self.__dict__.items()
                if k not in ("rng", "players", "fixture")}
        data["players"] = [asdict(p) for p in self.players]
        data["fixture"] = asdict(self.fixture) if self.fixture else None
        return data

    @classmethod
    def from_dict(cls, data: dict, rng: Optional[random.Random] = None) -> "Game":
        g = cls(rng)
        for k, v in data.items():
            if k == "players":
                g.players = [Player(**p) for p in v]
            elif k == "fixture":
                g.fixture = Fixture(**v) if v else None
            else:
                setattr(g, k, v)
        return g


def _clean_name(name: str, max_len: int, what: str) -> str:
    name = name.strip()
    if not name:
        raise GameError(f"Invalid {what} name")
    if not name[0].isalpha():
        raise GameError(f"Invalid {what} name")
    if len(name) > max_len:
        raise GameError(f"Max {max_len} chars")
    return name

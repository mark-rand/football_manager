"""Football Manager game engine (pure logic, no I/O)."""
from .game import (Bills, Fixture, Game, GameError, Outcome, Player,
                   SaleOffer, SeasonReport)
from .match import Chance, MatchResult, simulate_match

__all__ = ["Bills", "Chance", "Fixture", "Game", "GameError", "MatchResult",
           "Outcome", "Player", "SaleOffer", "SeasonReport", "simulate_match"]

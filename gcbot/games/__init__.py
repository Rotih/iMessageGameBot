"""Game registry: parse_share() turns a chat message into a Result, or None."""
from __future__ import annotations

from typing import Optional

from .base import REACTION_RE, Game, Result, normalize
from .erstwhile import Erstwhile
from .geodle import Geodle
from .krillion import Krillion
from .maptap import MapTap
from .perceptle import Perceptle
from .plain import Plain
from .wordle import Wordle

GAMES: list[Game] = [Wordle(), Geodle(), Plain(), Krillion(), Erstwhile(), MapTap(), Perceptle()]
BY_ID: dict[str, Game] = {g.id: g for g in GAMES}


def parse_share(text: str) -> Optional[Result]:
    """Return the first game share found in a message, ignoring tapbacks."""
    if not text or REACTION_RE.search(text):
        return None
    t = normalize(text)
    for game in GAMES:
        r = game.parse(t)
        if r is not None:
            return r
    return None


def find_game(name: str) -> Optional[Game]:
    n = name.strip().lower()
    for g in GAMES:
        if n in (g.id, g.name.lower()) or (n == "jetish" and g.id == "plain"):
            return g
    return None


__all__ = ["GAMES", "BY_ID", "Game", "Result", "parse_share", "find_game"]

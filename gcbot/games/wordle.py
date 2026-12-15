from __future__ import annotations

import re
from datetime import date
from typing import Optional

from .base import Game, Result, to_int

HEADER = re.compile(r"^\s*Wordle\s+(\d[\d,.]*)\s+([1-6Xx])\s*/\s*6(\*?)", re.MULTILINE)


class Wordle(Game):
    id = "wordle"
    name = "Wordle"
    url = "https://www.nytimes.com/games/wordle/index.html"
    emoji = "🟩"
    kind = "ratio"
    anchor_puzzle = 0
    anchor_date = date(2021, 6, 19)  # Wordle #0
    how_scored = "guesses used / guesses allowed (6 a game). A fail counts as 7. Lower is better."

    FAIL_VALUE = 7

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        g = m.group(2).upper()
        solved = g != "X"
        return Result(
            game=self.id,
            puzzle=to_int(m.group(1)),
            value=int(g) if solved else self.FAIL_VALUE,
            allowed=6,
            solved=solved,
            display=f"{g}/6",
            extra={"hard": m.group(3) == "*"},
        )

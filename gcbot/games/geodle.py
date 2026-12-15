from __future__ import annotations

import re
from datetime import date
from typing import Optional

from .base import Game, Result, to_int

HEADER = re.compile(r"geodle(?:\.me)?\s+#?(\d[\d,]*)\s+([1-7Xx])\s*/\s*7", re.IGNORECASE)
SQUARES = set("🟩🟥🟨🟧⬛⬜🔼🔽⬆⬇")
IGNORABLE = set("️︎‍ ")


def _grid_rows(text: str) -> list[str]:
    rows = []
    for line in text.split("\n"):
        chars = [c for c in line.strip() if c not in IGNORABLE]
        if chars and all(c in SQUARES for c in chars):
            rows.append("".join(chars))
    return rows


class Geodle(Game):
    id = "geodle"
    name = "Geodle"
    url = "https://geodle.me"
    emoji = "🌍"
    kind = "ratio"
    anchor_puzzle = 1679
    anchor_date = date(2026, 12, 14)
    how_scored = "guesses used / guesses allowed (7 a game). A fail counts as 8. Lower is better."

    FAIL_VALUE = 8

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        g = m.group(2).upper()
        # Geodle shows a failed game as "7/7" with a last row that isn't all green,
        # so the grid decides whether the 7th guess was right.
        if g == "X":
            solved = False
        else:
            rows = _grid_rows(text[m.end():])
            solved = not rows or set(rows[-1]) == {"🟩"}
        return Result(
            game=self.id,
            puzzle=to_int(m.group(1)),
            value=int(g) if solved else self.FAIL_VALUE,
            allowed=7,
            solved=solved,
            display=f"{g}/7" if solved else "X/7",
        )

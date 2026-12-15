from __future__ import annotations

import logging
import re
from datetime import date
from typing import Optional

from .base import Game, Result, to_int

log = logging.getLogger(__name__)

# "Krillion #152 🦐\n390\n..."
HEADER = re.compile(r"Krillion\s+#(\d+)[^\n]*\n\s*(\d[\d,]*)\s*(?=\n|$)", re.IGNORECASE)
MAX_SCORE = 700


class Krillion(Game):
    id = "krillion"
    name = "Krillion"
    url = "https://krillion.io"
    emoji = "🦐"
    kind = "sum"
    anchor_puzzle = 152
    anchor_date = date(2026, 12, 14)
    how_scored = f"total score (max {MAX_SCORE} a day). Higher is better."

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        score = to_int(m.group(2))
        if score > MAX_SCORE:
            log.warning("Ignoring Krillion #%s: score %s is above %s", m.group(1), score, MAX_SCORE)
            return None
        return Result(game=self.id, puzzle=int(m.group(1)), value=score, display=f"{score:,}")

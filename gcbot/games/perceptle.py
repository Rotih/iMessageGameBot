from __future__ import annotations

import logging
import re
from datetime import date
from typing import Optional

from .base import Game, Result

log = logging.getLogger(__name__)

# "Perceptle #151 - A (87)\n🔢 100  🎯 91  📐 99  🥁 76  ✂️ 70"
HEADER = re.compile(
    r"Perceptle\s+#?(\d+)\s*[-–—:]?\s*([A-Z][+-]?)\s*\(\s*(\d+)\s*\)",
    re.IGNORECASE,
)
# The five tests, in share order: Count, Track, Angle, Tempo, Split.
CATEGORIES = {"count": "🔢", "track": "🎯", "angle": "📐", "tempo": "🥁", "split": "✂"}
MAX_SCORE = 100


class Perceptle(Game):
    id = "perceptle"
    name = "Perceptle"
    url = "https://perceptle.com"
    emoji = "👁️"
    kind = "sum"
    anchor_puzzle = 151
    anchor_date = date(2026, 12, 15)
    how_scored = f"overall score (max {MAX_SCORE} a day). Higher is better."

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        puzzle, grade, score = int(m.group(1)), m.group(2).upper(), int(m.group(3))
        if score > MAX_SCORE:
            log.warning("Ignoring Perceptle #%s: score %s is above %s", puzzle, score, MAX_SCORE)
            return None
        extra: dict = {"grade": grade}
        # Category scores sit on the line after the header.
        rest = text[m.end():].split("\n", 2)
        line = rest[1] if len(rest) > 1 else ""
        for key, emoji in CATEGORIES.items():
            c = re.search(re.escape(emoji) + r"️?\s*(\d+)", line)
            if c:
                extra[key] = int(c.group(1))
        return Result(game=self.id, puzzle=puzzle, value=score, display=str(score), extra=extra)

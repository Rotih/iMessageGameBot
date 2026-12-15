from __future__ import annotations

import re
from datetime import date
from typing import Optional

from .base import Game, Result, to_int

# "Plain #58 ✈️ 4,696 m that one mid answer cooked me"
HEADER = re.compile(r"^\s*Plain\s+#(\d+)[^\d\n]*?(\d[\d,]*)\s*m\b", re.MULTILINE | re.IGNORECASE)
TOP = re.compile(r"Top\s+(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)


class Plain(Game):
    id = "plain"
    name = "Plain"
    url = "https://jetish.com"
    emoji = "✈️"
    kind = "sum"
    unit = " m"
    anchor_puzzle = 58
    anchor_date = date(2026, 12, 14)
    how_scored = "total altitude in metres. Higher is better."

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        metres = to_int(m.group(2))
        top = TOP.search(text)
        extra = {"top_pct": float(top.group(1))} if top else {}
        return Result(
            game=self.id,
            puzzle=int(m.group(1)),
            value=metres,
            display=f"{metres:,} m",
            extra=extra,
        )

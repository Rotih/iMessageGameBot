from __future__ import annotations

import logging
import re
from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

from .base import Game, Result, to_int

log = logging.getLogger(__name__)

MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]

# "www.maptap.gg December 15\n98🔥 99🔥 98🔥 100🎯 93🏆\nFinal score: 972"
# MapTap has no puzzle number: the header's date is the puzzle. It's stored as
# YYYYMMDD (20261215) so logs stay readable and dedupe is still per day.
# The \S* after "maptap.gg" eats leftovers of a markdown link ("[www.maptap.gg](").
# If the link was "https://...", normalize() removed it along with the name, so a
# line that starts with the date also counts; "Final score:" keeps that strict.
HEADER = re.compile(
    r"(?:maptap\.gg\S*[ \t]+|^[ \t]*)(" + "|".join(MONTHS) + r")[ \t]+(\d{1,2})\b"
    r"[^\n]*\n(?:[^\n]*\n){0,2}?[ \t]*Final\s+score:?[ \t]*(\d[\d,]*)",
    re.IGNORECASE | re.MULTILINE,
)
MAX_SCORE = 1000
TZ = ZoneInfo("America/New_York")


def _today() -> date:
    return datetime.now(TZ).date()


def _nearest_date(month: int, day: int, today: date) -> Optional[date]:
    """The share has no year: pick the one that puts the date closest to today."""
    best = None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:  # Feb 29 in a non-leap year, "April 31", ...
            continue
        if best is None or abs((d - today).days) < abs((best - today).days):
            best = d
    return best


class MapTap(Game):
    id = "maptap"
    name = "MapTap"
    url = "https://maptap.gg"
    emoji = "🗺️"
    kind = "sum"
    anchor_puzzle = 20261214
    anchor_date = date(2026, 12, 14)
    how_scored = f"final score (max {MAX_SCORE} a day). Higher is better."

    def __init__(self, clock=None):
        self._clock = clock  # None: today in New York (looked up per call, so tests can patch _today)

    # The puzzle "number" is the date itself, so day maths ignores anchors.
    def day_for(self, puzzle: int, anchors: Optional[dict] = None) -> date:
        return date(puzzle // 10000, puzzle // 100 % 100, puzzle % 100)

    def puzzle_for(self, day: date, anchors: Optional[dict] = None) -> int:
        return day.year * 10000 + day.month * 100 + day.day

    def parse(self, text: str) -> Optional[Result]:
        m = HEADER.search(text)
        if not m:
            return None
        month = MONTHS.index(m.group(1).lower()) + 1
        day = _nearest_date(month, int(m.group(2)), (self._clock or _today)())
        if day is None:
            return None
        score = to_int(m.group(3))
        if score > MAX_SCORE:
            log.warning("Ignoring MapTap %s: score %s is above %s", day, score, MAX_SCORE)
            return None
        return Result(game=self.id, puzzle=self.puzzle_for(day), value=score, display=f"{score:,}")

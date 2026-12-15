"""Leaderboard windows and per-game totals."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from typing import Optional

from .games import GAMES, Game
from .store import Store


@dataclass
class Window:
    label: str
    start: date
    end: date

    @property
    def single_day(self) -> bool:
        return self.start == self.end


def fmt_day(d: date) -> str:
    return f"{d:%a} {d:%b} {d.day}"


def fmt_range(a: date, b: date) -> str:
    if a.month == b.month:
        return f"{a:%b} {a.day}–{b.day}"
    return f"{a:%b} {a.day}–{b:%b} {b.day}"


def parse_window(token: str, today: date) -> Optional[Window]:
    t = token.strip().lower()
    if t in ("", "today", "now", "td"):
        return Window(f"Today · {fmt_day(today)}", today, today)
    if t in ("24", "24h", "yesterday", "yday", "y", "1d"):
        y = today - timedelta(days=1)
        return Window(f"Yesterday · {fmt_day(y)}", y, y)
    if t in ("all", "alltime", "all-time", "ever"):
        return Window("All time", date.min, today)
    if t in ("week", "w", "thisweek", "this-week", "this week", "tw"):
        start = today - timedelta(days=today.weekday())  # Monday
        end = start + timedelta(days=6)  # Sunday; the board resets Monday at midnight
        return Window(f"This week · {fmt_range(start, end)}", start, end)
    if t in ("lastweek", "last-week", "last week", "lw"):
        start = today - timedelta(days=today.weekday() + 7)
        end = start + timedelta(days=6)
        return Window(f"Last week · {fmt_range(start, end)}", start, end)
    if t in ("month", "m"):
        t = "30d"
    m = re.fullmatch(r"(\d{1,4})\s*(d|days?|w|wks?|weeks?|m|mo|months?)", t)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2)[0]
    days = n * (7 if unit == "w" else 30 if unit == "m" else 1)
    days = max(1, min(days, 3660))
    start = today - timedelta(days=days - 1)
    return Window(f"Last {days} days · {fmt_range(start, today)}", start, today)


@dataclass
class Row:
    who: str
    name: str
    value: float
    allowed: int
    games: int
    first_ts: str
    display: str = ""  # the single result as shared, e.g. "X/6" (used on one-day boards)

    def rank_key(self, game: Game):
        """Rows with equal rank keys are tied and share a place."""
        if game.kind == "ratio":
            # Fraction, so 4/6 and 8/12 compare equal without float noise.
            primary = Fraction(int(self.value), self.allowed) if self.allowed else Fraction(99)
        elif game.kind == "sum_low":
            primary = self.value
        else:
            primary = -self.value
        return (primary, -self.games)

    def sort_key(self, game: Game):
        # Earliest first only orders tied rows on the board; it doesn't break the tie.
        return (*self.rank_key(game), self.first_ts)


def board(store: Store, game: Game, window: Window) -> list[Row]:
    rows: dict[str, Row] = {}
    lo, hi = window.start.isoformat(), window.end.isoformat()
    for s in store.scores():
        if s["game"] != game.id or not (lo <= s["day"] <= hi):
            continue
        r = s["result"]
        row = rows.get(s["phone"])
        if row is None:
            row = rows[s["phone"]] = Row(s["phone"], store.name_for(s["phone"]), 0, 0, 0, s["ts"])
        row.value += r["value"]
        row.allowed += r.get("allowed", 0)
        row.games += 1
        row.first_ts = min(row.first_ts, s["ts"])
        row.display = r.get("display", "")
    return sorted(rows.values(), key=lambda r: r.sort_key(game))


def boards(store: Store, window: Window, games: Optional[list[Game]] = None) -> list[tuple[Game, list[Row]]]:
    out = []
    for g in games or GAMES:
        rows = board(store, g, window)
        if rows:
            out.append((g, rows))
    return out

"""Turn leaderboards into short iMessage text."""
from __future__ import annotations

from .games import Game
from .scoring import Row, Window

MEDALS = ["🥇", "🥈", "🥉"]


def _place(i: int) -> str:
    return MEDALS[i] if i < len(MEDALS) else f"{i + 1}."


def render_block(game: Game, rows: list[Row], window: Window, limit: int = 10) -> str:
    lines = [f"{game.emoji} {game.name}"]
    for i, r in enumerate(rows[:limit]):
        one = window.single_day and r.games == 1 and r.display
        total = r.display if one else game.fmt_total(r.value, r.allowed)
        count = "" if window.single_day else f" ({r.games})"
        lines.append(f"{_place(i)} {r.name} {total}{count}")
    if len(rows) > limit:
        lines.append(f"…and {len(rows) - limit} more")
    return "\n".join(lines)


def render_window(window: Window, blocks: list[tuple[Game, list[Row]]], limit: int = 10) -> str:
    head = f"🏆 {window.label}"
    if not blocks:
        return f"{head}\nNo scores yet."
    return head + "\n" + "\n\n".join(render_block(g, rows, window, limit) for g, rows in blocks)

"""Turn leaderboards into short iMessage text."""
from __future__ import annotations

from dataclasses import dataclass

from .games import Game
from .scoring import Row, Window

MEDALS = ["🥇", "🥈", "🥉"]


@dataclass
class LeaderboardSection:
    window: Window
    blocks: list[tuple[Game, list[Row]]]
    limit: int = 10


@dataclass
class LeaderboardReply:
    """Structured scores for cards, with the original text for CLI/accessibility/fallback."""

    sections: list[LeaderboardSection]

    def __str__(self) -> str:
        return "\n\n".join(render_window(s.window, s.blocks, s.limit) for s in self.sections)


KEYCAPS = {str(d): f"{d}\ufe0f\u20e3" for d in range(10)}


def _place(rank: int) -> str:
    """1-based rank as an emoji: medals for the podium, keycaps (4️⃣, 🔟, 1️⃣1️⃣) after."""
    if rank <= len(MEDALS):
        return MEDALS[rank - 1]
    if rank == 10:
        return "🔟"
    return "".join(KEYCAPS[c] for c in str(rank))


def ranks(game: Game, rows: list[Row]) -> list[int]:
    """Standard competition ranking: ties share a place and the next place is skipped (1, 1, 3)."""
    out: list[int] = []
    for i, r in enumerate(rows):
        tied = i > 0 and r.rank_key(game) == rows[i - 1].rank_key(game)
        out.append(out[-1] if tied else i + 1)
    return out


def render_block(game: Game, rows: list[Row], window: Window, limit: int = 10) -> str:
    lines = [f"{game.emoji} {game.name}"]
    places = ranks(game, rows)
    for i, r in enumerate(rows[:limit]):
        one = window.single_day and r.games == 1 and r.display
        total = r.display if one else game.fmt_total(r.value, r.allowed)
        count = "" if window.single_day else f" ({r.games})"
        lines.append(f"{_place(places[i])} {r.name} {total}{count}")
    if len(rows) > limit:
        lines.append(f"…and {len(rows) - limit} more")
    return "\n".join(lines)


def render_window(window: Window, blocks: list[tuple[Game, list[Row]]], limit: int = 10) -> str:
    head = f"🏆 {window.label}"
    if not blocks:
        return f"{head}\nNo scores yet."
    return head + "\n" + "\n\n".join(render_block(g, rows, window, limit) for g, rows in blocks)

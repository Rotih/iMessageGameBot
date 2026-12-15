"""Searchable leaderboard text with native iMessage formatting ranges."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict

from .games import Game
from .scoring import Row, Window


class TextFormatting(TypedDict):
    start: int
    length: int
    styles: list[Literal["bold", "italic"]]


@dataclass
class LeaderboardSection:
    window: Window
    blocks: list[tuple[Game, list[Row]]]
    limit: int = 10


@dataclass
class LeaderboardReply:
    content: str
    text_formatting: list[TextFormatting]

    def __str__(self) -> str:
        return self.content


def utf16_length(text: str) -> int:
    """Sendblue indexes the exact message in UTF-16 code units, not Python characters."""
    return len(text.encode("utf-16-le")) // 2


class _Text:
    def __init__(self):
        self.parts: list[str] = []
        self.formatting: list[TextFormatting] = []
        self.length = 0

    def add(self, text: str, style: Literal["bold", "italic"] | None = None) -> None:
        length = utf16_length(text)
        if style and length:
            self.formatting.append({"start": self.length, "length": length, "styles": [style]})
        self.parts.append(text)
        self.length += length

    def reply(self) -> LeaderboardReply:
        return LeaderboardReply("".join(self.parts), self.formatting)


def ranks(game: Game, rows: list[Row]) -> list[int]:
    """Standard competition ranking: ties share a place and the next place is skipped (1, 1, 3)."""
    out: list[int] = []
    for i, r in enumerate(rows):
        tied = i > 0 and r.rank_key(game) == rows[i - 1].rank_key(game)
        out.append(out[-1] if tied else i + 1)
    return out


def _count(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def render_leaderboard(sections: list[LeaderboardSection]) -> LeaderboardReply:
    text = _Text()
    text.add("DAILY WINS", "bold")
    text.add("\n")
    for section_index, section in enumerate(sections):
        if section_index:
            text.add("\n\n\n")
        title, _, dates = section.window.label.partition(" · ")
        text.add(title, "bold")
        if dates:
            text.add(" · ")
            text.add(dates, "italic")
        if not section.blocks:
            text.add("\n\nNo scores yet.")
        else:
            players = {row.who for _, rows in section.blocks for row in rows}
            scores = sum(row.games for _, rows in section.blocks for row in rows)
            text.add("\n")
            text.add(" · ".join((_count(len(players), "player"),
                                 _count(len(section.blocks), "game"), _count(scores, "score"))), "italic")
        for game, rows in section.blocks:
            text.add("\n\n╭─ ")
            text.add(game.name, "bold")
            places = ranks(game, rows)
            leaders = places.count(1)
            if leaders > 1:
                text.add("\n│ ")
                text.add(f"{leaders} tied for first", "italic")
            for index, row in enumerate(rows[:section.limit]):
                one = section.window.single_day and row.games == 1 and row.display
                total = row.display if one else game.fmt_total(row.value, row.allowed)
                text.add("\n│ ")
                text.add(f"{places[index]}. {row.name} — ", "bold" if places[index] == 1 else None)
                text.add(total, "bold" if places[index] == 1 else None)
                if not section.window.single_day:
                    text.add(f" · {row.games} played", "italic")
            if len(rows) > section.limit:
                text.add("\n│ ")
                text.add(f"+ {len(rows) - section.limit} more", "italic")
            direction = "Lower" if game.kind in ("ratio", "sum_low") else "Higher"
            text.add("\n╰─ ")
            text.add(f"{direction} is better · {_count(len(rows), 'player')}", "italic")
    return text.reply()

"""Render structured leaderboard results as portable, bounded PNG attachments."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .games import Game
from .render import LeaderboardReply, LeaderboardSection, ranks
from .scoring import Row

WIDTH, MAX_HEIGHT = 800, 1800
TOP, BOTTOM, GAP = 204, 76, 20
PANEL_HEADER, ROW_HEIGHT, PANEL_FOOTER = 100, 76, 44
INK, MUTED, GREEN = "#172B29", "#657673", "#217451"
ASSETS = Path(__file__).with_name("assets")


@dataclass
class Card:
    caption: str
    png: bytes


@dataclass
class Panel:
    game: Game
    rows: list[Row]
    places: list[int]
    offset: int
    total: int
    hidden: int

    @property
    def height(self) -> int:
        return PANEL_HEADER + len(self.rows) * ROW_HEIGHT + PANEL_FOOTER


@lru_cache(maxsize=32)
def font(size: int, bold: bool = False):
    name = "NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf"
    return ImageFont.truetype(str(ASSETS / name), size)


def _fit(text: str, face, width: int) -> str:
    if face.getlength(text) <= width:
        return text
    while text and face.getlength(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


@lru_cache(maxsize=1024)
def _supported(character: str) -> bool:
    face = font(26)
    missing = face.getmask("\U0010ffff")
    glyph = face.getmask(character)
    return character.isspace() or (glyph.size, bytes(glyph)) != (missing.size, bytes(missing))


def _pages(section: LeaderboardSection) -> list[list[Panel]]:
    pages: list[list[Panel]] = [[]]
    used = TOP
    for game, rows in section.blocks:
        shown = rows[:section.limit]
        places = ranks(game, rows)
        offset = 0
        while offset < len(shown):
            room = (MAX_HEIGHT - BOTTOM - used - PANEL_HEADER - PANEL_FOOTER - GAP) // ROW_HEIGHT
            if room < 1:
                pages.append([])
                used = TOP
                continue
            count = min(room, len(shown) - offset)
            panel = Panel(game, shown[offset:offset + count], places[offset:offset + count],
                          offset, len(rows), len(rows) - len(shown) if offset + count == len(shown) else 0)
            pages[-1].append(panel)
            used += panel.height + GAP
            offset += count
    return pages


def _draw_page(section: LeaderboardSection, panels: list[Panel], page: int, total_pages: int) -> bytes:
    height = TOP + sum(p.height + GAP for p in panels) + BOTTOM if panels else 490
    image = Image.new("RGB", (WIDTH, height), "#F3F6F4")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((36, 34, 42, 62), radius=3, fill=GREEN)
    draw.text((56, 35), "DAILY WINS", font=font(20, True), fill=GREEN)
    title, _, dates = section.window.label.partition(" · ")
    draw.text((36, 80), title, font=font(48, True), fill=INK)
    draw.text((38, 149), dates or "Every score, from the beginning", font=font(23), fill=MUTED)
    if total_pages > 1:
        draw.text((764, 39), f"{page} / {total_pages}", font=font(20), fill=MUTED, anchor="ra")

    y = TOP
    for panel in panels:
        draw.rounded_rectangle((32, y, 768, y + panel.height), radius=22, fill="#FFFFFF", outline="#E0E7E2")
        draw.text((56, y + 21), panel.game.name, font=font(29, True), fill=INK)
        direction = "LOWER IS BETTER" if panel.game.kind in ("ratio", "sum_low") else "HIGHER IS BETTER"
        draw.text((56, y + 64), direction, font=font(15), fill=MUTED)
        draw.text((740, y + 64), "SCORE" if section.window.single_day else "TOTAL / PLAYED",
                  font=font(15), fill=MUTED, anchor="ra")
        for index, (row, rank) in enumerate(zip(panel.rows, panel.places)):
            row_y = y + PANEL_HEADER + index * ROW_HEIGHT
            if rank == 1:
                draw.rounded_rectangle((44, row_y, 756, row_y + ROW_HEIGHT - 6), radius=12, fill="#ECF6EF")
            elif index:
                draw.line((60, row_y - 3, 740, row_y - 3), fill="#EDF0ED")
            draw.text((84, row_y + 16), str(rank), font=font(27, True),
                      fill=GREEN if rank == 1 else MUTED, anchor="ma")
            draw.text((124, row_y + 17), _fit(row.name, font(26, True), 335),
                      font=font(26, True), fill=INK)
            score = (row.display if section.window.single_day and panel.game.kind == "ratio" and row.display
                     else panel.game.fmt_total(row.value, row.allowed))
            score_font = font(28, True)
            if score_font.getlength(score) > 252:
                score_font = font(20, True)
            if score_font.getlength(score) > 252:
                raise ValueError("Score too wide for a card; use the full text reply")
            draw.text((740, row_y + (14 if section.window.single_day else 5)), score,
                      font=score_font, fill=INK, anchor="ra")
            if not section.window.single_day:
                draw.text((740, row_y + 44), f"{row.games} played", font=font(17), fill=MUTED, anchor="ra")
        footer = f"{panel.total} player{'s' if panel.total != 1 else ''}"
        if panel.offset or len(panel.rows) < panel.total:
            footer = f"Showing {panel.offset + 1}–{panel.offset + len(panel.rows)} of {panel.total}"
        if panel.hidden:
            footer += f"  ·  {panel.hidden} more not shown"
        draw.text((58, y + panel.height - 33), footer, font=font(16), fill=MUTED)
        y += panel.height + GAP

    if not panels:
        draw.rounded_rectangle((32, TOP, 768, TOP + 176), radius=22, fill="#FFFFFF", outline="#E0E7E2")
        draw.text((60, TOP + 34), "A fresh board", font=font(29, True), fill=INK)
        draw.text((60, TOP + 88), "No scores yet. Share a result to get started.", font=font(23), fill=MUTED)
    draw.text((38, height - 47), "Puzzle days follow New York time", font=font(17), fill=MUTED)
    draw.text((762, height - 47), "DAILY WINS", font=font(16, True), fill=GREEN, anchor="ra")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def render_cards(reply: LeaderboardReply) -> list[Card]:
    """No network or disk writes. Unsupported names fall back to lossless text at send time."""
    for section in reply.sections:
        for _, rows in section.blocks:
            if any(not _supported(c) for row in rows[:section.limit] for c in row.name):
                raise ValueError("A player name needs a font unavailable in cards")
    cards = []
    for section in reply.sections:
        pages = _pages(section)
        for number, panels in enumerate(pages, 1):
            caption = section.window.label
            if len(pages) > 1:
                caption += f" · {number}/{len(pages)}"
            cards.append(Card(caption, _draw_page(section, panels, number, len(pages))))
    return cards

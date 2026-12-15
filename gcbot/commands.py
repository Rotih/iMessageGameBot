"""Slash commands. Anything that isn't a known command returns None (no reply)."""
from __future__ import annotations

import random
import re
from datetime import date, datetime
from typing import Callable, Optional

from .games import GAMES, find_game
from .render import render_window
from .scoring import boards, parse_window
from .store import Store

PONG_EMOJI = ["🏓", "🦐", "✈️", "🟩", "🌍", "💼", "🎯", "🔥", "👋", "🤖", "🫡", "⚡️"]

PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)")

HELP = (
    "🤖 Daily games bot\n"
    "/leaderboard: today + last 7 days\n"
    "/leaderboard 24: yesterday\n"
    "/leaderboard 7d | 30d | all\n"
    "/leaderboard wordle 7d: one game\n"
    "/register Name (555)123-4567\n"
    "/register Name: name yourself\n"
    "/games · /ping · /help\n"
    "Just post your share text and it's counted."
)


def normalize_phone(raw: str) -> Optional[str]:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return "+1" + digits
    if len(digits) == 11 and digits.startswith("1"):
        return "+" + digits
    return None


def pretty_phone(e164: str) -> str:
    d = re.sub(r"\D", "", e164)
    if len(d) == 11 and d.startswith("1"):
        return f"({d[1:4]}) {d[4:7]}-{d[7:]}"
    return e164


def clean_name(s: str) -> str:
    s = "".join(c for c in s if c.isprintable()).strip().strip('"“”\'')
    s = re.sub(r"\s+", " ", s)
    return s[:30]


class Commands:
    def __init__(self, store: Store, today: Callable[[], date], now: Callable[[], datetime]):
        self.store = store
        self.today = today
        self.now = now
        self.table = {
            "leaderboard": self.leaderboard,
            "lb": self.leaderboard,
            "board": self.leaderboard,
            "register": self.register,
            "games": self.games,
            "ping": self.ping,
            "help": self.help,
        }

    def handle(self, text: str, sender: str) -> Optional[str]:
        m = re.match(r"^\s*/([A-Za-z]+)\b(.*)$", text or "", re.DOTALL)
        if not m:
            return None
        fn = self.table.get(m.group(1).lower())
        return fn(m.group(2).strip(), sender) if fn else None

    # ---------- commands ----------
    def leaderboard(self, args: str, sender: str) -> str:
        today = self.today()
        tokens = args.split()
        game = None
        if tokens and find_game(tokens[0]):
            game = find_game(tokens.pop(0))
        games = [game] if game else None
        limit = 25 if game else 10
        if tokens:
            w = parse_window(" ".join(tokens), today)
            if w is None:
                return "Try /leaderboard, /leaderboard 24, /leaderboard 7d, 30d or all."
            return render_window(w, boards(self.store, w, games), limit)
        t, wk = parse_window("today", today), parse_window("7d", today)
        return (
            render_window(t, boards(self.store, t, games), limit)
            + "\n\n"
            + render_window(wk, boards(self.store, wk, games), limit)
        )

    def register(self, args: str, sender: str) -> str:
        m = PHONE_RE.search(args)
        if m:
            who = normalize_phone(m.group(0))
            if who is None:
                return "Couldn't read that number. Try /register Name (555)123-4567"
            name = clean_name(args[: m.start()] + " " + args[m.end():])
        else:
            who = sender
            name = clean_name(args)
        if not name:
            return "Usage: /register Name (555)123-4567, or /register Name for yourself"
        self.store.set_name(who, name, self.now())
        label = pretty_phone(who) if who.startswith("+") else who
        return f"✅ {label} is now {name}"

    def games(self, args: str, sender: str) -> str:
        lines = ["🎮 Tracked games"]
        for g in GAMES:
            lines.append(f"{g.emoji} {g.name}: {g.url}")
        return "\n".join(lines)

    def ping(self, args: str, sender: str) -> str:
        return f"Pong {random.choice(PONG_EMOJI)}"

    def help(self, args: str, sender: str) -> str:
        return HELP

"""Routes one inbound group message: command → reply, share → stored score, else ignored."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .commands import Commands
from .games import BY_ID, parse_share
from .render import LeaderboardReply
from .store import Store

log = logging.getLogger(__name__)

COMMAND_MAX_AGE = timedelta(minutes=3)  # don't answer old commands after downtime
DAYS_BEHIND_ALLOWED = 1  # yesterday's puzzle still counts (late posts, archive plays)


@dataclass
class Inbound:
    handle: str
    group_id: str
    sender: str
    content: str
    sent_at: datetime  # timezone-aware
    is_reaction: bool = False
    participants: tuple[str, ...] = ()  # everyone in the chat except the bot's own line


class GroupChat:
    def __init__(self, name: str, group_id: str, store: Store, bot: "Bot"):
        self.name = name
        self.group_id = group_id
        self.store = store
        self.commands = Commands(store, bot.today, bot.now)
        self.dirty = False


class Bot:
    def __init__(self, tz: ZoneInfo, clock=None):
        self.tz = tz
        self._clock = clock  # tests can pass a function returning an aware datetime
        self.chats: dict[str, GroupChat] = {}

    def add_group(self, name: str, group_id: str, store: Store) -> GroupChat:
        chat = GroupChat(name, group_id, store, self)
        self.chats[group_id] = chat
        return chat

    def now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(self.tz)

    def today(self) -> date:
        return self.now().astimezone(self.tz).date()

    def is_seen(self, msg: Inbound) -> bool:
        chat = self.chats.get(msg.group_id)
        return chat is not None and chat.store.seen(msg.handle)

    def handle(self, msg: Inbound) -> str | LeaderboardReply | None:
        """Process one message. Returns reply text for the group, or None."""
        chat = self.chats.get(msg.group_id)
        if chat is None or msg.is_reaction or not msg.handle or chat.store.seen(msg.handle):
            return None
        chat.store.mark_seen(msg.handle)
        chat.dirty = True
        # /inactive: everyone in the chat is tracked from the first message the bot sees
        # them in; sending anything (not a tapback) resets their clock.
        for who in msg.participants:
            chat.store.note_member(who, msg.sent_at)
        chat.store.touch(msg.sender, msg.sent_at)
        text = msg.content or ""

        if text.lstrip().startswith("/"):
            age = self.now() - msg.sent_at
            if age > COMMAND_MAX_AGE:
                log.info("[%s] skipping old command (%s old): %s", chat.name, age, text[:40])
                return None
            reply = chat.commands.handle(text, msg.sender)
            if reply:
                log.info("[%s] command from %s: %s", chat.name, msg.sender, text.split()[0])
            return reply

        result = parse_share(text)
        if result is None:
            return None
        game = BY_ID[result.game]
        day = game.day_for(result.puzzle, chat.store.anchors)
        today = self.today()
        if day < today - timedelta(days=DAYS_BEHIND_ALLOWED) or day > today + timedelta(days=1):
            log.info(
                "[%s] skipping %s #%s from %s: puzzle day %s is outside the window (today %s)",
                chat.name, game.name, result.puzzle, msg.sender, day, today,
            )
            return None
        ts = msg.sent_at.astimezone(self.tz)
        if chat.store.add_score(msg.sender, result, day, ts, msg.handle):
            log.info("[%s] %s %s #%s %s", chat.name, msg.sender, game.name, result.puzzle, result.display)
        else:
            log.info("[%s] duplicate %s #%s from %s ignored", chat.name, game.name, result.puzzle, msg.sender)
        return None

    def flush(self) -> None:
        for chat in self.chats.values():
            if chat.dirty:
                chat.store.save()
                chat.dirty = False

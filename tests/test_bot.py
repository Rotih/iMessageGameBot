import itertools
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from gcbot.bot import Bot, Inbound
from gcbot.commands import normalize_phone
from gcbot.scoring import parse_window
from gcbot.store import Store

NY = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 15, 9, 30, tzinfo=NY)  # Wordle 2005, Geodle 1680, Plain 59 day

ALEX, PRIYA, SAM = "+15555550101", "+15555550102", "+15555550103"
_ids = itertools.count()


@pytest.fixture
def bot(tmp_path):
    clock = {"now": NOW}
    b = Bot(NY, clock=lambda: clock["now"])
    b.add_group("main", "g-main", Store(tmp_path / "scores-main.json"))
    b.add_group("test", "g-test", Store(tmp_path / "scores-test.json"))
    b.clock = clock
    return b


def say(bot, sender, text, group="g-main", ago=timedelta(seconds=5)):
    msg = Inbound(f"h{next(_ids)}", group, sender, text, bot.now() - ago)
    reply = bot.handle(msg)
    bot.flush()
    return reply


def wordle(n, guesses):
    return f"Wordle {n:,} {guesses}/6\n\n🟩🟩🟩🟩🟩"


def test_ignores_junk_and_unknown_commands(bot):
    assert say(bot, ALEX, "lol") is None
    assert say(bot, ALEX, "/dance") is None
    assert say(bot, ALEX, "https://jetish.com/c/FUQRW5") is None
    assert bot.chats["g-main"].store.data["scores"] == {}


def test_ping_and_games(bot):
    assert say(bot, ALEX, "/ping").startswith("Pong ")
    games = say(bot, ALEX, "/GAMES")
    assert "https://geodle.me" in games and "https://www.nytimes.com/games/wordle" in games


def test_first_submission_wins(bot):
    say(bot, ALEX, wordle(2005, 3))
    say(bot, ALEX, wordle(2005, 1))  # trying again doesn't overwrite
    s = list(bot.chats["g-main"].store.scores())
    assert len(s) == 1 and s[0]["result"]["value"] == 3


def test_same_message_handle_processed_once(bot):
    msg = Inbound("dup", "g-main", ALEX, "/ping", NOW)
    assert bot.handle(msg) is not None
    assert bot.handle(msg) is None


def test_old_puzzles_skipped_yesterday_kept(bot):
    say(bot, ALEX, wordle(2003, 4))  # two days ago: skipped
    say(bot, ALEX, wordle(2004, 4))  # yesterday (archive / late post): counted
    days = sorted(s["day"] for s in bot.chats["g-main"].store.scores())
    assert days == ["2026-12-14"]


def test_late_night_post_counts_for_puzzle_day(bot):
    bot.clock["now"] = datetime(2026, 12, 16, 0, 20, tzinfo=NY)
    say(bot, ALEX, wordle(2005, 4))
    assert next(iter(bot.chats["g-main"].store.scores()))["day"] == "2026-12-15"


def test_old_commands_not_answered(bot):
    assert say(bot, ALEX, "/ping", ago=timedelta(minutes=10)) is None


def test_test_group_has_its_own_file(bot, tmp_path):
    say(bot, ALEX, wordle(2005, 3), group="g-test")
    assert bot.chats["g-main"].store.data["scores"] == {}
    data = json.loads((tmp_path / "scores-test.json").read_text())
    assert len(data["scores"]) == 1
    assert say(bot, ALEX, "/ping", group="g-other") is None  # unknown groups ignored


def test_leaderboard_today_and_week(bot):
    say(bot, ALEX, "/register Alex")
    say(bot, PRIYA, f"/register Priya {PRIYA[2:]}")
    say(bot, ALEX, wordle(2004, 5))  # yesterday
    say(bot, PRIYA, wordle(2004, 3))
    say(bot, ALEX, wordle(2005, 2))  # today
    say(bot, PRIYA, wordle(2005, 4))
    say(bot, SAM, "Wordle 2,005 X/6\n\n⬛⬛⬛⬛⬛")
    say(bot, ALEX, "Plain #59 ✈️ 4,000 m\n🎯")
    say(bot, PRIYA, "Plain #59 ✈️ 5,500 m\n🎯")

    out = say(bot, SAM, "/leaderboard")
    today, week = out.split("\n\n🏆 ")
    assert today.startswith("🏆 Today · Tue Dec 15")
    assert "🥇 Alex 2/6\n🥈 Priya 4/6\n🥉 ••• 0103 X/6" in today
    assert "🥇 Priya 5,500 m\n🥈 Alex 4,000 m" in today
    assert week.startswith("Last 7 days · Dec 9–15")
    # Alex and Priya tie at 7/12 over 2 games; Alex posted first
    assert "🥇 Alex 7/12 (2)\n🥈 Priya 7/12 (2)\n🥉 ••• 0103 7/6 (1)" in week


def test_leaderboard_yesterday_and_single_game(bot):
    say(bot, ALEX, wordle(2004, 5))
    say(bot, ALEX, wordle(2005, 2))
    y = say(bot, ALEX, "/leaderboard 24")
    assert y.startswith("🏆 Yesterday · Mon Dec 14") and "••• 0101 5/6" in y
    assert "Yesterday" in say(bot, ALEX, "/lb 24h")
    only = say(bot, ALEX, "/leaderboard wordle 7d")
    assert "Wordle" in only and "Plain" not in only
    assert say(bot, ALEX, "/leaderboard banana").startswith("Try /leaderboard")


def test_empty_leaderboard(bot):
    assert "No scores yet." in say(bot, ALEX, "/leaderboard")


@pytest.mark.parametrize(
    "args,who,name",
    [
        ("Alex (555)555-0199", "+15555550199", "Alex"),
        ("(555) 555-0199 Alex", "+15555550199", "Alex"),
        ("Alex 5555550199", "+15555550199", "Alex"),
        ("Alex 555-555-0199", "+15555550199", "Alex"),
        ("Mary Jane +1 555 555 0199", "+15555550199", "Mary Jane"),
        ("Dev", ALEX, "Dev"),
    ],
)
def test_register_formats(bot, args, who, name):
    reply = say(bot, ALEX, f"/register {args}")
    assert reply.startswith("✅")
    assert bot.chats["g-main"].store.data["users"][who]["name"] == name


def test_register_needs_a_name(bot):
    assert say(bot, ALEX, "/register (555)555-0199").startswith("Usage")


def test_normalize_phone():
    assert normalize_phone("(555)123-4567") == "+15551234567"
    assert normalize_phone("15551234567") == "+15551234567"
    assert normalize_phone("12345") is None


def test_windows():
    t = NOW.date()
    assert parse_window("7d", t).start.isoformat() == "2026-12-09"
    assert parse_window("1w", t).start.isoformat() == "2026-12-09"
    assert parse_window("30d", t).start.isoformat() == "2026-11-16"
    assert parse_window("all", t).label == "All time"
    assert parse_window("bogus", t) is None


def test_store_survives_reload_and_corruption(tmp_path):
    p = tmp_path / "scores-main.json"
    s = Store(p)
    s.set_name(ALEX, "Alex", NOW)
    s.save()
    assert Store(p).name_for(ALEX) == "Alex"
    p.write_text("{not json")  # simulate a corrupted file
    assert Store(p).name_for(ALEX) == "Alex"  # restored from today's backup


EMAIL_USER = "2someone@example.com"


def test_register_email_user_by_label(bot):
    # An iMessage-email user posts a score; the board shows them as "2someone".
    say(bot, EMAIL_USER, wordle(2005, 3))
    assert "2someone 3/6" in say(bot, ALEX, "/leaderboard")
    reply = say(bot, ALEX, "/register 2someone Varenya")
    assert reply == f"✅ {EMAIL_USER} is now Varenya"
    users = bot.chats["g-main"].store.data["users"]
    assert users[EMAIL_USER]["name"] == "Varenya" and ALEX not in users
    assert "Varenya 3/6" in say(bot, ALEX, "/leaderboard")


@pytest.mark.parametrize("args", ["Varenya 2someone@example.com", "2Someone@Example.com Varenya"])
def test_register_by_email(bot, args):
    say(bot, EMAIL_USER, wordle(2005, 3))
    say(bot, ALEX, f"/register {args}")
    assert bot.chats["g-main"].store.data["users"][EMAIL_USER]["name"] == "Varenya"


def test_register_email_before_they_post(bot):
    say(bot, ALEX, "/register Sam sam@icloud.com")
    assert bot.chats["g-main"].store.data["users"]["sam@icloud.com"]["name"] == "Sam"


def test_sum_low_kind_ranks_lowest_first():
    from gcbot.games.base import Game
    from gcbot.scoring import Row

    g = Game()
    g.kind = "sum_low"
    fast = Row("a", "A", 30, 0, 1, "1")
    slow = Row("b", "B", 90, 0, 1, "0")
    assert sorted([slow, fast], key=lambda r: r.sort_key(g))[0] is fast

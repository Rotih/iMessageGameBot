import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from sendblue_api import SendblueAPI

from gcbot.commands import Commands
from gcbot.games import BY_ID
from gcbot.render import LeaderboardReply, LeaderboardSection, render_leaderboard
from gcbot.scoring import Row, parse_window
from gcbot.sendblue_client import Sendblue
from gcbot.store import Store

TODAY = date(2026, 12, 15)


def section(window="today", rows=None, limit=10):
    if rows is None:
        rows = [Row("1", "Alex", 2, 6, 1, "1", "2/6"),
                Row("2", "Priya", 3, 6, 1, "2", "3/6")]
    return LeaderboardSection(parse_window(window, TODAY), [(BY_ID["wordle"], rows)], limit)


def styled_segments(reply):
    encoded = reply.content.encode("utf-16-le")
    result = []
    previous_end = 0
    for span in reply.text_formatting:
        start, end = span["start"] * 2, (span["start"] + span["length"]) * 2
        assert previous_end <= start < end <= len(encoded)
        # Decoding fails if a range splits an emoji's surrogate pair.
        result.append((encoded[start:end].decode("utf-16-le"), span["styles"]))
        previous_end = end
    return result


def test_readable_searchable_content_and_native_hierarchy():
    reply = render_leaderboard([section()])
    assert str(reply) == "DAILY WINS\nToday · Tue Dec 15\n2 players · 1 game · 2 scores\n\n╭─ Wordle\n│ 1. Alex — 2/6\n│ 2. Priya — 3/6\n╰─ Lower is better · 2 players"
    assert styled_segments(reply) == [
        ("DAILY WINS", ["bold"]), ("Today", ["bold"]), ("Tue Dec 15", ["italic"]),
        ("2 players · 1 game · 2 scores", ["italic"]),
        ("Wordle", ["bold"]),
        ("1. Alex — ", ["bold"]), ("2/6", ["bold"]),
        ("Lower is better · 2 players", ["italic"]),
    ]
    assert "**" not in reply.content and "🏆" not in reply.content


def test_scoreboard_summary_counts_unique_players_and_scores_before_truncation():
    wordle = [Row("a", "Alex", 4, 12, 2, "1"), Row("b", "Sam", 3, 6, 1, "2"),
              Row("c", "Sam", 12, 18, 3, "3")]
    plain = [Row("a", "Alex", 10000, 0, 4, "1"), Row("d", "Priya", 8000, 0, 2, "2")]
    reply = render_leaderboard([LeaderboardSection(parse_window("week", TODAY),
                               [(BY_ID["wordle"], wordle), (BY_ID["plain"], plain)], limit=1)])
    assert "4 players · 2 games · 12 scores" in reply.content
    assert "╰─ Lower is better · 3 players" in reply.content and "╰─ Higher is better · 2 players" in reply.content
    assert "+ 2 more" in reply.content and "+ 1 more" in reply.content
    assert "Sam" not in reply.content  # hidden rows still contribute to the summary


def test_single_player_grammar_and_joint_leaders_include_hidden_rows():
    solo = render_leaderboard([section(rows=[Row("1", "Alex", 2, 6, 1, "1", "2/6")])])
    assert "1 player · 1 game · 1 score" in solo.content
    assert "╰─ Lower is better · 1 player" in solo.content
    assert "tied" not in solo.content
    rows = [Row(str(i), name, 2, 6, 1, str(i), "2/6") for i, name in enumerate(["Alex", "Priya", "Sam"])]
    tied = render_leaderboard([section(rows=rows, limit=1)])
    assert "╭─ Wordle\n│ 3 tied for first" in tied.content
    assert ("1. Alex — ", ["bold"]) in styled_segments(tied)


def test_utf16_ranges_preserve_emoji_cjk_accents_and_combining_names():
    rows = [Row(str(i), name, 3, 6, 1, str(i), "3/6")
            for i, name in enumerate(["Alex🔥", "李", "Éléonore", "Jose\u0301", "👩🏽‍💻 Sam"])]
    reply = render_leaderboard([section(rows=rows), section("week", rows)])
    for row in rows:
        assert reply.content.count(row.name) == 2
    segments = styled_segments(reply)
    assert segments.count(("3/6", ["bold"])) == 10
    assert segments.count((" · 1 played", ["italic"])) == 5
    # Native formatting uses UTF-16 offsets even after non-BMP names.
    second_score = reply.content.index("3/6", reply.content.index("李"))
    span = next(s for s in reply.text_formatting
                if s["start"] == len(reply.content[:second_score].encode("utf-16-le")) // 2)
    assert span["start"] == len(reply.content[:second_score].encode("utf-16-le")) // 2


def test_ties_failed_guesses_limits_and_multi_period_layout():
    rows = [Row(str(i), f"Player {i}", score, 6, 1, str(i), display)
            for i, (score, display) in enumerate([(2, "2/6"), (2, "2/6"), (7, "X/6"), (7, "X/6")])]
    reply = render_leaderboard([section(rows=rows, limit=3), section("week", rows, 3)])
    assert "│ 1. Player 0 — 2/6\n│ 1. Player 1 — 2/6\n│ 3. Player 2 — X/6\n│ + 1 more" in reply.content
    assert "\n\n\nThis week · Dec 14–20\n4 players · 1 game · 4 scores\n\n╭─ Wordle" in reply.content
    assert "3. Player 2 — 7/6 · 1 played" in reply.content
    assert "Player 3" not in reply.content
    assert reply.content.count("DAILY WINS") == 1
    assert styled_segments(reply).count(("2/6", ["bold"])) == 4
    assert ("X/6", ["bold"]) not in styled_segments(reply)


@pytest.mark.parametrize("window", ["today", "week", "yesterday", "lastweek", "30d", "all"])
def test_empty_boards_keep_period_and_date(window):
    period = parse_window(window, TODAY)
    reply = render_leaderboard([LeaderboardSection(period, [])])
    assert reply.content == "DAILY WINS\n" + period.label + "\n\nNo scores yet."
    assert styled_segments(reply)[0][1] == ["bold"]


@pytest.mark.parametrize("command", ["/leaderboard", "/lb", "/daily", "/weekly", "/yesterday",
                                     "/lastweek", "/monthly", "/alltime", "/daily wordle"])
def test_commands_keep_same_content_when_styles_are_disabled(tmp_path, command):
    commands = Commands(Store(tmp_path / "scores.json"), lambda: TODAY,
                        lambda: datetime(2026, 12, 15, tzinfo=ZoneInfo("America/New_York")))
    rich = commands.handle(command, "test")
    plain = commands.handle(command + " --text", "test")
    assert isinstance(rich, LeaderboardReply)
    assert isinstance(plain, str) and plain == rich.content


@pytest.mark.parametrize("formatted", [True, False])
def test_wire_payload_is_always_text_with_optional_native_styles(formatted):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"status": "SENT", "message_handle": "test"})

    reply = render_leaderboard([section()])
    sb = Sendblue.__new__(Sendblue)
    sb.from_number = "+15555550100"
    with SendblueAPI(api_key="test", api_secret="test", max_retries=0,
                     http_client=httpx.Client(transport=httpx.MockTransport(handle))) as sdk:
        sb.client = sdk
        sb.send_group("group-test", reply if formatted else str(reply))
    assert len(requests) == 1
    assert requests[0].url.path == "/api/send-group-message"
    body = json.loads(requests[0].content)
    assert body["content"] == str(reply) and body["group_id"] == "group-test"
    assert body["from_number"] == sb.from_number
    assert "media_url" not in body and "app_card" not in body
    if formatted:
        assert body["text_formatting"] == reply.text_formatting
    else:
        assert "text_formatting" not in body


def test_send_timeout_does_not_send_a_second_message():
    requests = []

    def handle(request):
        requests.append(request)
        raise httpx.ReadTimeout("timed out", request=request)

    sb = Sendblue.__new__(Sendblue)
    sb.from_number = "+15555550100"
    from sendblue_api import APITimeoutError
    with SendblueAPI(api_key="test", api_secret="test", max_retries=0,
                     http_client=httpx.Client(transport=httpx.MockTransport(handle))) as sdk:
        sb.client = sdk
        with pytest.raises(APITimeoutError):
            sb.send_group("group-test", render_leaderboard([section()]))
    assert len(requests) == 1


def test_reference_preview_escapes_names_and_uses_exact_styles():
    from gcbot.preview import styled_html

    reply = render_leaderboard([section(rows=[Row("1", "Alex🔥 <&>", 2, 6, 1, "1", "2/6")])])
    preview = styled_html(reply)
    assert "<strong>Today</strong> · <em>Tue Dec 15</em>" in preview
    assert "<strong>1. Alex🔥 &lt;&amp;&gt; — </strong><strong>2/6</strong>" in preview

from datetime import date, datetime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import httpx
import pytest
import sendblue_api
from PIL import Image

from gcbot.cards import MAX_HEIGHT, WIDTH, render_cards
from gcbot.commands import Commands
from gcbot.games import GAMES, BY_ID
from gcbot.render import LeaderboardReply, LeaderboardSection
from gcbot.scoring import Row, parse_window
from gcbot.sendblue_client import Sendblue
from gcbot.store import Store

TODAY = date(2026, 12, 15)


def reply(count=3, window="today", games=None, limit=10):
    rows = [Row(str(i), ["Alex", "Priya", "Sam"][i % 3], 3 + i, 6, 1, str(i), "X/6" if i == 0 else "4/6")
            for i in range(count)]
    return LeaderboardReply([LeaderboardSection(parse_window(window, TODAY),
                             [(g, rows) for g in games or [BY_ID["wordle"]]], limit)])


def client():
    sb = Sendblue.__new__(Sendblue)
    sb.from_number = "+15555550100"
    sb.upload_headers = {"sb-api-key-id": "test-key", "sb-api-secret-key": "test-secret"}
    sb.client = SimpleNamespace(groups=SimpleNamespace(send_message=Mock()))
    return sb


@pytest.mark.parametrize("window", ["today", "week", "yesterday", "lastweek", "30d", "all"])
def test_cards_are_valid_pngs_with_period_captions(window):
    result = reply(window=window)
    card, = render_cards(result)
    assert card.caption == result.sections[0].window.label
    image = Image.open(BytesIO(card.png))
    assert image.format == "PNG" and image.width == WIDTH
    assert 0 < image.height <= MAX_HEIGHT
    assert len(image.getcolors(image.width * image.height)) > 100


def test_long_boards_paginate_with_bounded_dimensions_and_all_shown_rows(monkeypatch):
    drawn_names = []
    from PIL import ImageDraw
    original = ImageDraw.ImageDraw.text

    def record(self, xy, text, *args, **kwargs):
        drawn_names.append(text)
        return original(self, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    result = reply(count=27, games=GAMES, limit=25)
    for game_index, (_, rows) in enumerate(result.sections[0].blocks):
        # Give each panel distinct row objects to check every visible row once.
        result.sections[0].blocks[game_index] = (GAMES[game_index], [
            Row(str(i), f"Player {game_index}-{i}", i + 1, 6, 1, str(i), "3/6") for i in range(27)
        ])
    cards = render_cards(result)
    assert len(cards) > 1
    for number, card in enumerate(cards, 1):
        assert card.caption.endswith(f"{number}/{len(cards)}")
        assert Image.open(BytesIO(card.png)).height <= MAX_HEIGHT
    for game_index in range(len(GAMES)):
        for i in range(25):
            assert drawn_names.count(f"Player {game_index}-{i}") == 1
        assert f"Player {game_index}-25" not in drawn_names


def test_card_ranks_ties_failures_and_empty_state(monkeypatch):
    drawn = []
    from PIL import ImageDraw
    original = ImageDraw.ImageDraw.text

    def record(self, xy, text, *args, **kwargs):
        drawn.append(text)
        return original(self, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    result = reply()
    rows = result.sections[0].blocks[0][1]
    rows[1].value = rows[0].value
    render_cards(result)
    assert drawn.count("1") == 2 and "3" in drawn and "2" not in drawn
    assert "X/6" in drawn
    render_cards(LeaderboardReply([LeaderboardSection(parse_window("today", TODAY), [])]))
    assert "A fresh board" in drawn


def test_names_fit_and_supported_accents_render():
    result = reply()
    result.sections[0].blocks[0][1][0].name = "Éléonore " * 5
    assert render_cards(result)
    result.sections[0].blocks[0][1][0].name = "李"
    with pytest.raises(ValueError, match="font"):
        render_cards(result)
    assert "李" in str(result)  # text fallback preserves the name


@pytest.mark.parametrize("command", ["/leaderboard", "/lb", "/daily", "/weekly", "/yesterday",
                                     "/lastweek", "/monthly", "/alltime", "/daily wordle"])
def test_commands_offer_structured_cards_and_explicit_text(tmp_path, command):
    commands = Commands(Store(tmp_path / "scores.json"), lambda: TODAY,
                        lambda: datetime(2026, 12, 15, tzinfo=ZoneInfo("America/New_York")))
    rich = commands.handle(command, "test")
    plain = commands.handle(command + " --text", "test")
    assert isinstance(rich, LeaderboardReply)
    assert isinstance(plain, str) and plain == str(rich)


def test_upload_and_send_card_use_documented_media_contract(monkeypatch):
    sb = client()
    post = Mock(return_value=httpx.Response(201, json={"media_url": "https://cdn.example/Leaderboard.png"},
                                           request=httpx.Request("POST", "https://api.sendblue.com/api/upload-file")))
    monkeypatch.setattr(httpx, "post", post)
    sb.send_group("group-a", reply())
    args, kwargs = post.call_args
    assert args == ("https://api.sendblue.com/api/upload-file",)
    assert kwargs["headers"] == sb.upload_headers
    filename, png, mime = kwargs["files"]["file"]
    assert (filename, mime) == ("Leaderboard.png", "image/png")
    Image.open(BytesIO(png)).verify()
    sb.client.groups.send_message.assert_called_once_with(
        content="Today · Tue Dec 15", media_url="https://cdn.example/Leaderboard.png",
        from_number=sb.from_number, group_id="group-a",
    )


@pytest.mark.parametrize("failure", [ValueError("bad JSON"), OSError("font failed"),
                                     httpx.ConnectError("offline")])
def test_preparation_failure_falls_back_once_before_sending(monkeypatch, failure):
    sb = client()
    result = reply()
    result.sections += reply(window="week").sections
    sb._upload_card = Mock(side_effect=["https://cdn.example/first.png", failure])
    sb.send_group("group-a", result)
    sb.client.groups.send_message.assert_called_once_with(
        content=str(result), from_number=sb.from_number, group_id="group-a",
    )


def test_send_failure_never_retries_as_text():
    sb = client()
    sb._upload_card = Mock(return_value="https://cdn.example/card.png")
    sb.client.groups.send_message.side_effect = sendblue_api.APIConnectionError(
        request=httpx.Request("POST", "https://api.sendblue.com/api/send-group-message")
    )
    with pytest.raises(sendblue_api.APIConnectionError):
        sb.send_group("group-a", reply())
    assert sb.client.groups.send_message.call_count == 1


def test_unsupported_name_uses_text_without_upload():
    sb = client()
    sb._upload_card = Mock()
    result = reply()
    result.sections[0].blocks[0][1][0].name = "李"
    sb.send_group("group-a", result)
    sb._upload_card.assert_not_called()
    sb.client.groups.send_message.assert_called_once_with(
        content=str(result), from_number=sb.from_number, group_id="group-a",
    )


def test_all_pages_are_uploaded_before_sending_in_order():
    sb = client()
    result = reply()
    result.sections += reply(window="week").sections
    sb._upload_card = Mock(side_effect=["https://cdn.example/today.png", "https://cdn.example/week.png"])

    def verify_prepared(**kwargs):
        assert sb._upload_card.call_count == 2

    sb.client.groups.send_message.side_effect = verify_prepared
    sb.send_group("group-a", result)
    calls = sb.client.groups.send_message.call_args_list
    assert [call.kwargs["media_url"] for call in calls] == [
        "https://cdn.example/today.png", "https://cdn.example/week.png",
    ]
    assert all(call.kwargs["group_id"] == "group-a" for call in calls)


@pytest.mark.parametrize("data", [{}, {"media_url": "http://example/a.png"}, {"media_url": 1}, []])
def test_invalid_upload_responses_are_rejected(monkeypatch, data):
    monkeypatch.setattr(httpx, "post", Mock(return_value=httpx.Response(
        201, json=data, request=httpx.Request("POST", "https://api.sendblue.com/api/upload-file")
    )))
    with pytest.raises(ValueError, match="HTTPS"):
        client()._upload_card(b"png")


def test_utility_text_skips_image_upload():
    sb = client()
    sb._upload_card = Mock()
    sb.send_group("group-a", "Pong")
    sb._upload_card.assert_not_called()
    sb.client.groups.send_message.assert_called_once_with(
        content="Pong", from_number=sb.from_number, group_id="group-a",
    )

"""Reproducible local rich-text preview with fictional scores; never sends a message.

Run: python -m gcbot.preview --output /tmp/gcbot-preview
"""
from __future__ import annotations

import argparse
import html
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from .bot import Bot, Inbound
from .render import LeaderboardReply
from .store import Store


def sample_reply(command: str = "/daily") -> LeaderboardReply:
    now = datetime(2026, 12, 15, 9, 30, tzinfo=ZoneInfo("America/New_York"))
    with TemporaryDirectory() as directory:
        bot = Bot(ZoneInfo("America/New_York"), clock=lambda: now)
        bot.add_group("preview", "preview", Store(Path(directory) / "scores.json"))
        number = 0
        for person, guesses, yesterday, metres in [("Alex", 2, 5, 4000), ("Priya", 3, 4, 5500), ("Sam", 4, 5, 3800)]:
            for content in [f"/register {person}", f"Wordle 2,005 {guesses}/6\n🟩🟩🟩🟩🟩",
                            f"Wordle 2,004 {yesterday}/6\n🟩🟩🟩🟩🟩",
                            f"Plain #59 ✈️ {metres:,} m\n🎯"]:
                number += 1
                bot.handle(Inbound(str(number), "preview", person, content, now))
        result = bot.handle(Inbound("preview-command", "preview", "Alex", command, now))
        if not isinstance(result, LeaderboardReply):
            raise ValueError("Preview requires a leaderboard command without --text")
        return result


def styled_html(reply: LeaderboardReply) -> str:
    """Render the exact UTF-16 ranges as safe HTML for a local reference preview."""
    encoded = reply.content.encode("utf-16-le")
    parts = []
    cursor = 0
    for span in reply.text_formatting:
        start, end = span["start"] * 2, (span["start"] + span["length"]) * 2
        parts.append(html.escape(encoded[cursor:start].decode("utf-16-le")))
        tag = "strong" if span["styles"] == ["bold"] else "em"
        parts.append(f"<{tag}>{html.escape(encoded[start:end].decode('utf-16-le'))}</{tag}>")
        cursor = end
    parts.append(html.escape(encoded[cursor:].decode("utf-16-le")))
    return "".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--command", default="/daily")
    args = parser.parse_args()
    reply = sample_reply(args.command)
    args.output.mkdir(parents=True, exist_ok=True)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Daily Wins — rich text preview</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5f7;color:#1d1d1f;font-family:system-ui,sans-serif}
main{max-width:960px;margin:0 auto;padding:40px}h1{font-size:28px;margin:8px 0 12px;letter-spacing:-.6px}
.intro{color:#616166;font-size:15px;margin-bottom:32px}
.comparison{display:grid;grid-template-columns:1fr 1fr;gap:32px;align-items:start}
h2{font-size:13px;letter-spacing:1px;color:#616166;margin:0 0 16px}
.bubble{padding:24px;background:#e9e9eb;border-radius:24px;font-size:18px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.note{font-size:12px;line-height:1.6;color:#616166;margin-top:24px}
@media(max-width:650px){main{padding:24px}.comparison{grid-template-columns:1fr}}
</style><main><h1>Clean. Searchable. Still a message.</h1>
<div class="intro">Open-sided text panels with participation totals, emphasized leaders, and clear ties.</div>
<div class="comparison"><section><h2>UNSTYLED FALLBACK</h2><div class="bubble">"""
    page += html.escape(str(reply)) + '</div></section><section><h2>NATIVE STYLES</h2><div class="bubble">'
    page += styled_html(reply) + '</div></section></div><p class="note">Local reference preview from the actual content and formatting ranges. '
    page += "Not a live Messages capture; Apple client typography may differ. No image is sent by the bot.</p></main></html>"
    (args.output / "index.html").write_text(page)
    (args.output / "message.txt").write_text(reply.content)
    print(args.output / "index.html")


if __name__ == "__main__":
    main()

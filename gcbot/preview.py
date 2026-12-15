"""Reproducible local card preview with fictional scores; never sends a message.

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
from .cards import render_cards
from .render import LeaderboardReply
from .store import Store


def sample_reply(command: str = "/daily") -> LeaderboardReply:
    now = datetime(2026, 12, 15, 9, 30, tzinfo=ZoneInfo("America/New_York"))
    with TemporaryDirectory() as directory:
        bot = Bot(ZoneInfo("America/New_York"), clock=lambda: now)
        bot.add_group("preview", "preview", Store(Path(directory) / "scores.json"))
        number = 0
        for person, guesses, metres in [("Alex", 2, 4000), ("Priya", 3, 5500), ("Sam", 4, 3800)]:
            for content in [f"/register {person}", f"Wordle 2,005 {guesses}/6\n🟩🟩🟩🟩🟩",
                            f"Plain #59 ✈️ {metres:,} m\n🎯"]:
                number += 1
                bot.handle(Inbound(str(number), "preview", person, content, now))
        result = bot.handle(Inbound("preview-command", "preview", "Alex", command, now))
        if not isinstance(result, LeaderboardReply):
            raise ValueError("Preview requires a leaderboard command without --text")
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--command", default="/daily")
    args = parser.parse_args()
    reply = sample_reply(args.command)
    args.output.mkdir(parents=True, exist_ok=True)
    cards = render_cards(reply)
    for index, card in enumerate(cards, 1):
        (args.output / f"card-{index}.png").write_bytes(card.png)
    images = "".join(f'<img src="card-{i}.png" alt="{html.escape(card.caption, quote=True)}">'
                     for i, card in enumerate(cards, 1))
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Daily Wins — leaderboard preview</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#e8ede9;color:#172b29;font-family:system-ui,sans-serif}
main{max-width:1160px;margin:0 auto;padding:44px 40px}h1{font-size:30px;margin:8px 0 12px;letter-spacing:-.7px}
.eyebrow{font-size:12px;letter-spacing:2px;font-weight:700;color:#217451}.intro{color:#586c64;font-size:15px;margin-bottom:32px}
.comparison{display:grid;grid-template-columns:1fr 1.35fr;gap:40px;align-items:start}
h2{font-size:13px;letter-spacing:1.4px;color:#586c64;margin:0 0 16px}.bubble{padding:24px;background:#fff;border-radius:22px;font-size:18px;line-height:1.6;white-space:pre-wrap}
img{width:100%;display:block;border-radius:22px;box-shadow:0 8px 32px #17392a13;margin-bottom:16px}
.note{font-size:12px;line-height:1.6;color:#586c64;margin-top:24px}
@media(max-width:650px){main{padding:24px}.comparison{grid-template-columns:1fr}}
</style><main><div class="eyebrow">DAILY WINS / MESSAGE DESIGN</div>
<h1>A clearer view of the leaderboard</h1>
<div class="intro">Readable rankings, aligned scores, and a little room to breathe.</div>
<div class="comparison"><section><h2>BEFORE · TEXT REPLY</h2><div class="bubble">"""
    page += html.escape(str(reply)) + '</div></section><section><h2>AFTER · IMAGE ATTACHMENT</h2>'
    page += images + "</section></div><p class=\"note\">Local preview using fictional players and the production card renderer. "
    page += "Not a live iMessage capture. Add --text to any leaderboard command for copyable results.</p></main></html>"
    (args.output / "index.html").write_text(page)
    print(args.output / "index.html")


if __name__ == "__main__":
    main()

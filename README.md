# iMessageGameBot

This is a repository for an iMessageGameBot I have created for the Daily Wins GC.

The bot watches the group chat through [Sendblue](https://docs.sendblue.com/api/) and picks out share texts from seven daily games. It ignores everything else, keeps a separate leaderboard for each game, and answers a few slash commands. It runs headless on a Raspberry Pi as a systemd service.

| Game | Total shown | Best |
|---|---|---|
| Wordle | guesses used / guesses allowed (6 a game). A fail counts as 7. | lower |
| Geodle | guesses used / guesses allowed (7 a game). A fail counts as 8. | lower |
| Plain (jetish.com) | total metres | higher |
| Krillion | total score, max 700 a day | higher |
| Erstwhile | total % return | higher |
| MapTap | total final score, max 1,000 a day | higher |
| Perceptle | total overall score, max 100 a day | higher |

## How it works

- **Polling:** the bot polls Sendblue every 5 s while the chat is active, every 30 s after 10 quiet minutes, and every 60 s from 1 to 7 am Pacific (puzzle days still follow New York time). On a rate-limit or server error it backs off.
- **Recognising shares:** each share is matched on its header line ("Wordle 2,005 5/6", "Plain #58", "geodle.me 1680 7/7"…), so it doesn't matter whether the link arrives in the same text or a separate one. Tapbacks that quote a share are ignored.
- **Which day a score counts for:** the puzzle number sets the day (MapTap has none, so the date in its share is used, with the year taken as the nearest one). All seven games reset at midnight New York time. Today's and yesterday's puzzles count, older ones are skipped, and each person's first submission for a puzzle wins.
- **Storage:** each group has its own JSON file (`scores-main.json`, `scores-test.json`). Files are written atomically, with daily backups kept for 14 days.
- **Replies:** the bot replies only to commands. It stays silent on scores.

## Commands

| Command | Reply |
|---|---|
| `/leaderboard` (or `/lb`) | today and this week (Monday–Sunday; resets Monday at midnight New York time) |
| `/leaderboard 24` (`24h`, `yesterday`) | yesterday |
| `/leaderboard lastweek` | last Monday–Sunday |
| `/leaderboard 7d` · `30d` · `2w` · `all` | rolling windows |
| `/leaderboard wordle` (or `wordle 7d`) | one game only: today and this week, or any window |
| `/daily` | today's leaderboard only |
| `/weekly` | this week's leaderboard only (Monday–Sunday) |
| `/yesterday` | yesterday's leaderboard |
| `/lastweek` | last Monday–Sunday's leaderboard |
| `/monthly` | rolling last 30 days, including today |
| `/alltime` | all-time leaderboard |
| `/register Name (555)123-4567` | names a number (any common format) |
| `/register Name` | names yourself |
| `/inactive` | everyone in the chat, most recently active first, with time since their last message ("5h", "3d", "2w 1d"). People join the list from the first message the bot sees after the update; `+` means they haven't posted since. |
| `/games` | the games, with links |
| `/ping` | `Pong 🦐` (a random emoji) |
| `/help` | the command list |

Each leaderboard shortcut accepts an optional game, e.g. `/daily wordle`, `/weekly maptap`, or `/monthly plain`. Without a game, it shows all games with scores in that period. Days and weeks follow New York time; `/monthly` is a rolling 30-day window, not a calendar month.

### Searchable rich-text leaderboards

Leaderboards are ordinary text messages with lightweight `╭─`, `│`, and `╰─` panels, numbered ranks, and optional native bold/italic styling. The panels stay open on the right, so they do not depend on fixed-width fonts or aligned columns. Each period starts with a compact count of unique players, games, and submitted scores. Each game panel calls out ties for first and ends with its scoring direction and participation count. Period/game headings and first-place rows are bold; dates, participation details, and puzzle counts are italic. Summaries include players below the display limit, and ties receive equal emphasis. Names and scores stay searchable, selectable, copyable, and available to screen readers. No image attachments or media uploads are used.

[Sendblue's native text formatting](https://docs.sendblue.com/api/resources/groups/methods/send_message/) requires an updated V2 Mac worker/native helper on macOS 15+ and compatible Apple Messages clients. Older workers, AppleScript paths, and other transports receive the same readable text without styles. Formatting ranges use UTF-16 offsets, so names containing emoji or non-Latin characters are preserved correctly.

Add `--text` to omit formatting metadata: `/daily --text`, `/weekly wordle --text`, or `/lb wordle 7d --text`. The message content is identical. Other commands keep their existing text replies. The existing limits of 10 players per game (25 when filtering to one game) still apply.

Generate a local HTML reference preview from the exact message and formatting ranges, using fictional players and no network calls:

```bash
.venv/bin/python -m gcbot.preview --output /tmp/gcbot-rich-text-preview
open /tmp/gcbot-rich-text-preview/index.html  # or open the file in any browser
```

## Configuration: `.env`

Copy `.env.example` to `.env` and fill it in. The real `.env` is git-ignored.

| Variable | |
|---|---|
| `SENDBLUE_API_API_KEY`, `SENDBLUE_API_API_SECRET` | from the Sendblue dashboard |
| `SENDBLUE_FROM_NUMBER` | the bot's Sendblue number, `+1XXXXXXXXXX` |
| `GCBOT_GROUP_ID` | the real group chat |
| `GCBOT_TEST_GROUP_ID` | optional test group, with its own score file |
| `GCBOT_TZ`, `GCBOT_POLL_*`, `GCBOT_CATCHUP_HOURS`, `GCBOT_DATA_DIR`, `GCBOT_LOG_LEVEL` | optional, see `.env.example` |

## Raspberry Pi setup (one time)

```bash
git clone https://github.com/dsmasrani/iMessageGameBot.git
sudo iMessageGameBot/deploy/install.sh
sudo nano /opt/gcbot/.env          # keys, number, group ids
sudo systemctl start gcbot
journalctl -u gcbot -f             # watch it run
```

The bot lives in `/opt/gcbot`, runs as the `gcbot` user, and keeps its scores in `/var/lib/gcbot`. systemd restarts it if it crashes or hangs, and starts it on boot.

## Updating

Push to GitHub, then on the Pi run:

```bash
sudo /opt/gcbot/deploy/update.sh
```

The script pulls `main`, reinstalls dependencies, runs the tests, and restarts the bot. If the tests fail or the bot doesn't come back up, it rolls back by itself. Before every update it also backs up the score files.

## Local development

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest              # tests, built from real share texts
.venv/bin/python -m gcbot repl          # fake group chat in the terminal, no Sendblue needed
.venv/bin/python -m gcbot today         # today's puzzle number per game
.venv/bin/python -m gcbot discover      # list the group ids your Sendblue line can see
.venv/bin/python -m gcbot say --group test "hello"   # check sending works
.venv/bin/python -m gcbot run --dry-run              # poll for real, log replies instead of sending
```

If a game's puzzle numbering ever drifts, add an override to that group's score file, for example `"anchors": {"plain": [60, "2026-12-16"]}`. Each entry is a puzzle number and the New York date it ran.

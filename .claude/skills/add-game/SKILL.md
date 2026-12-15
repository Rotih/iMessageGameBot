---
name: add-game
description: Add a new daily game to the iMessage scoreboard bot. Interviews the user about the game's share text and scoring, writes the parser, registers it (which also adds it to /games and the leaderboard), adds tests from real share texts, and updates the README. Use when the user says "add a game", "track <game>", "/add-game", or pastes a share text from a game the bot doesn't know.
---

# Add a game to the scoreboard bot

The bot finds share texts in the group chat, turns each into a `Result`, and keeps one leaderboard per game. A game is one module in `gcbot/games/`. Adding it to `GAMES` in `gcbot/games/__init__.py` is all it takes to make it show up in `/games`, on `/leaderboard`, and in `/leaderboard <game>`. Nothing else lists games by hand.

Work through the phases in order. Don't write code until phase 1 is answered.

## Phase 1: interview

Ask with AskUserQuestion where the answer is a choice, and in plain chat for anything to paste. Skip a question if the user already answered it.

1. **Share texts.** Ask them to paste 2–4 real share texts, copied exactly from the chat: a good day, a bad or failed day, and one with chatter or the link if they have it. These become the tests, and nothing else is as reliable. If they only have one, continue, but say the parser is less certain.
2. **Name, link, emoji.** The game's name as people say it, its https link (for `/games`, and it must be tappable, so a full `https://` URL), and one emoji. Suggest an emoji from the share text if there's an obvious one.
3. **What gets counted.** Which number in the share is the score? Show them the candidate numbers you see in their sample and ask which one.
4. **Scoring kind.** Ask which fits:
   - **Guesses out of a limit** (like Wordle 4/6): `kind = "ratio"`. Total shown as guesses used / guesses allowed, lower is better. Ask what a fail looks like and what it should count as (Wordle: X/6 counts as 7; Geodle: a 7/7 with a non-green last row counts as 8).
   - **Points, higher is better** (like Krillion, Plain metres, Erstwhile %): `kind = "sum"`.
   - **Lower is better, summed** (times, strokes, mistakes): `kind = "sum_low"`.
5. **Limits and edge cases.** A maximum (or minimum) possible score, so typos and bad parses are rejected (Krillion rejects above 700). Is the score ever negative, a decimal, a percent, or a time like 1:23? Is there a hard mode or other variant to note?
6. **Units and display.** How a total should read on the board: plain number, a unit (" m", "s"), a percent, or a time.
7. **Puzzle number and day.** Every share must carry a puzzle number, since the number decides which day it counts for (days reset at midnight New York time). Ask what today's puzzle number is, or which date their sample is from. That gives `anchor_puzzle` and `anchor_date`. If the game has no puzzle number at all, stop and tell them: the bot's dedupe and day logic need one, and supporting that is a bigger change, not this skill.

Then repeat back a one-paragraph summary (what's counted, how totals read, best direction, fail rule, limits, anchor) and ask them to confirm before writing code.

## Phase 2: write the game

1. Create `gcbot/games/<id>.py`, `<id>` lowercase with no spaces. Copy the shape of the closest existing game:
   - `krillion.py`: a points game with a maximum.
   - `wordle.py` / `geodle.py`: a ratio game with a fail rule.
   - `plain.py`: a number with a unit and extra info kept in `extra`.
   - `erstwhile.py`: decimals, percents, signs, a custom `fmt_value`.
2. Set the class attributes: `id`, `name`, `url`, `emoji`, `kind`, `unit`, `anchor_puzzle`, `anchor_date`, `how_scored` (one short sentence, ending "Higher is better." or "Lower is better.").
3. Write `parse(text)`, which gets text already passed through `normalize()` (NFKC, URLs removed, odd spaces fixed):
   - Anchor the regex on the game's **header line** (its name plus the puzzle number), never on the link, so a share works with or without the link and with the link sent as a separate text.
   - Be lenient on chatter after the header, commas in numbers ("2,005"), and an optional `#`. Use `re.IGNORECASE`.
   - Be strict enough that a passing mention ("did anyone do <game> today? 5 for me") is **not** a share. If the game's name is a common word, require the puzzle number right after it.
   - Return `Result(game=self.id, puzzle=..., value=..., display=...)`. `display` is the score as the user would say it ("4/6", "X/6", "4,945 m", "520"). For ratio games, also set `allowed` (the guess limit) and `solved`.
   - Return `None` and `log.warning` for out-of-range scores.
4. Register it: import it in `gcbot/games/__init__.py` and append an instance to `GAMES`. The order there is the order in `/games` and on the leaderboard. Put a game with a loose regex **after** games with specific headers, since the first match wins.
5. If people call the game by another name too, add that alias to `find_game` (see the `jetish` alias for Plain) so `/leaderboard <alias>` works.
6. Only if the scoring fits none of `ratio`, `sum`, `sum_low`: extend `Row.sort_key` in `gcbot/scoring.py` and `Game.fmt_total` in `gcbot/games/base.py`, and tell the user you did.

## Phase 3: tests

1. Add every pasted share to `SAMPLES` in `tests/samples.py`, exactly as pasted, with the expected `(game, puzzle, value, display)`. Before saving, replace any real names, emails or phone numbers in the samples with made-up ones (555 numbers, example.com); the repo may be public.
2. Add negative samples expecting `None`: the link alone, a passing mention of the game's name with a number, a tapback quoting the share (`Loved “<share>”`), and an out-of-range score if there's a limit.
3. Add an anchor check in `tests/test_parsers.py::test_puzzle_days`: `BY_ID["<id>"].day_for(<anchor_puzzle>) == date(...)`.
4. Run `.venv/bin/python -m pytest -q`. All tests must pass, including the old ones: a new regex can steal another game's shares.

## Phase 4: check it end to end

Run each of these and show the user the output:

```bash
.venv/bin/python -m gcbot today
```
The new game's puzzle number for today should match what the game shows today. Ask the user to confirm.

```bash
printf '%s\n' "<sample share>" "." "/games" "." "/leaderboard" "." | .venv/bin/python -m gcbot repl --store /tmp/gcbot-addgame.json
```
Use the scratchpad directory instead of `/tmp` if you have one. Check that the share is counted, `/games` lists the new game with its link, and the leaderboard shows it with the expected total. Delete that store file afterwards.

## Phase 5: docs and hand-off

1. Add a row to the games table in `README.md` (game, total shown, best direction), and fix the "five daily games" / "All five games" counts.
2. Summarize for the user: the files changed, how a total will read on the board, and anything you weren't sure of.
3. Don't commit or push unless the user asks. When they do, remind them that the Pi picks it up with:
   ```bash
   sudo /opt/gcbot/deploy/update.sh
   ```
   Old shares of the new game posted before the update aren't counted retroactively. Only shares the bot sees after the restart (plus its 12-hour catch-up window) are.

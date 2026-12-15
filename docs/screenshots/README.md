# Leaderboard preview

`leaderboard-card.png` is the actual PNG produced by `gcbot.cards.render_cards`, using the fictional sample players in `gcbot.preview`. It is a local rendering, not a live iMessage screenshot.

Regenerate it with:

```bash
.venv/bin/python -m gcbot.preview --output /tmp/gcbot-preview
cp /tmp/gcbot-preview/card-1.png docs/screenshots/leaderboard-card.png
```

The generated HTML also provides a before/after comparison with the original text reply. No Sendblue credentials or network calls are used by the preview.

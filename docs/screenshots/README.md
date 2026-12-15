# Rich-text reference preview

`leaderboard-rich-text.png` illustrates the exact content and native bold/italic ranges produced by `gcbot.render.render_leaderboard`, using fictional sample players. It shows daily and weekly text panels, including participation summaries, scoring directions, and a shared weekly lead. This is a local typography reference, not a live Messages screenshot; iOS/macOS rendering can differ.

The image is documentation only. The bot sends text and formatting metadata, never this image or any image attachment.

Generate a portable HTML preview and the actual message text without dependencies beyond the bot's existing requirements:

```bash
.venv/bin/python -m gcbot.preview --output /tmp/gcbot-rich-text-preview
```

Open `/tmp/gcbot-rich-text-preview/index.html` to inspect both versions. No Sendblue credentials or network calls are used.

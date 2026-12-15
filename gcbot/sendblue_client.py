"""Thin wrapper around the official Sendblue SDK (pip install sendblue)."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from sendblue_api import SendblueAPI

from .bot import Inbound
from .cards import render_cards
from .config import Config
from .render import LeaderboardReply

log = logging.getLogger(__name__)


def to_inbound(d, own_number: str = "") -> Inbound:
    sent = d.date_sent or d.date_updated or datetime.now(timezone.utc)
    if sent.tzinfo is None:
        sent = sent.replace(tzinfo=timezone.utc)
    return Inbound(
        handle=d.message_handle or "",
        group_id=d.group_id or "",
        sender=d.from_number or d.number or "",
        content=d.content or "",
        sent_at=sent,
        is_reaction=bool(getattr(d, "is_reaction", False)),
        participants=tuple(p for p in (getattr(d, "participants", None) or []) if p and p != own_number),
    )


class Sendblue:
    def __init__(self, cfg: Config):
        cfg.require_sendblue()
        self.from_number = cfg.from_number
        self.upload_headers = {"sb-api-key-id": cfg.api_key, "sb-api-secret-key": cfg.api_secret}
        self.client = SendblueAPI(
            api_key=cfg.api_key, api_secret=cfg.api_secret, max_retries=1, timeout=20.0
        )

    def recent(self, limit: int = 50, offset: int = 0) -> tuple[list[Inbound], bool]:
        """Newest-first inbound messages on our line. Returns (messages, has_more)."""
        resp = self.client.messages.list(
            is_outbound="false",
            sendblue_number=self.from_number,
            order_by="createdAt",
            order_direction="desc",
            limit=limit,
            offset=offset,
        )
        data = resp.data or []
        has_more = bool(resp.pagination and resp.pagination.has_more)
        return [to_inbound(d, self.from_number) for d in data], has_more

    def raw_recent(self, limit: int = 50):
        return self.client.messages.list(
            is_outbound="false",
            sendblue_number=self.from_number,
            order_by="createdAt",
            order_direction="desc",
            limit=limit,
        ).data or []

    def _upload_card(self, png: bytes) -> str:
        response = httpx.post(
            "https://api.sendblue.com/api/upload-file",
            headers=self.upload_headers,
            files={"file": ("Leaderboard.png", png, "image/png")},
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()
        url = data.get("media_url") if isinstance(data, dict) else None
        if not isinstance(url, str) or urlparse(url).scheme != "https" or not urlparse(url).netloc:
            raise ValueError("Sendblue upload did not return a valid HTTPS media URL")
        return url

    def send_group(self, group_id: str, content: str | LeaderboardReply) -> None:
        if isinstance(content, LeaderboardReply):
            # Prepare every attachment before sending any message. A failed upload can
            # safely fall back to text; a send timeout cannot (it may have delivered).
            try:
                cards = render_cards(content)
                uploads = [(card, self._upload_card(card.png)) for card in cards]
            except (OSError, ValueError, httpx.HTTPError) as exc:
                log.warning("Card preparation failed (%s); sending text", type(exc).__name__)
            else:
                for card, url in uploads:
                    self.client.groups.send_message(
                        content=card.caption, media_url=url,
                        from_number=self.from_number, group_id=group_id,
                    )
                return
        self.client.groups.send_message(
            content=str(content), from_number=self.from_number, group_id=group_id
        )

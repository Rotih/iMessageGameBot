"""Settings, loaded from the environment and a .env file at the repo root."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return
    try:
        load_dotenv(ROOT / ".env", override=False)
    except OSError:
        pass  # e.g. unreadable under systemd, where EnvironmentFile already set everything


def _group_id(raw: str) -> str:
    v = (raw or "").strip().strip('"\'')
    return v[3:] if v.lower().startswith("id=") else v


def _int(name: str, default: int) -> int:
    v = os.environ.get(name, "").strip()
    return int(v) if v else default


@dataclass
class Config:
    api_key: str = ""
    api_secret: str = ""
    from_number: str = ""
    groups: dict = field(default_factory=dict)  # name -> Sendblue group_id
    tz: ZoneInfo = ZoneInfo("America/New_York")
    poll_active: int = 5
    poll_idle: int = 30
    poll_night: int = 60
    # Night mode has its own clock: puzzle days follow New York, the group sleeps on Pacific time.
    night_tz: ZoneInfo = ZoneInfo("America/Los_Angeles")
    night_start: int = 1  # hour, inclusive
    night_end: int = 7  # hour, exclusive
    catchup_hours: int = 12
    data_dir: Path = ROOT / "data"
    log_level: str = "INFO"

    def data_file(self, group_name: str) -> Path:
        return self.data_dir / f"scores-{group_name}.json"

    def require_sendblue(self) -> None:
        missing = [
            n
            for n, v in (
                ("SENDBLUE_API_API_KEY", self.api_key),
                ("SENDBLUE_API_API_SECRET", self.api_secret),
                ("SENDBLUE_FROM_NUMBER", self.from_number),
            )
            if not v
        ]
        if missing:
            raise SystemExit(f"Missing in .env: {', '.join(missing)}")


def load_config() -> Config:
    _load_dotenv()
    e = os.environ
    groups = {}
    if _group_id(e.get("GCBOT_GROUP_ID", "")):
        groups["main"] = _group_id(e["GCBOT_GROUP_ID"])
    if _group_id(e.get("GCBOT_TEST_GROUP_ID", "")):
        groups["test"] = _group_id(e["GCBOT_TEST_GROUP_ID"])
    data_dir = Path(e.get("GCBOT_DATA_DIR", "").strip() or ROOT / "data")
    if not data_dir.is_absolute():
        data_dir = ROOT / data_dir
    return Config(
        api_key=e.get("SENDBLUE_API_API_KEY", "").strip(),
        api_secret=e.get("SENDBLUE_API_API_SECRET", "").strip(),
        from_number=e.get("SENDBLUE_FROM_NUMBER", "").strip(),
        groups=groups,
        tz=ZoneInfo(e.get("GCBOT_TZ", "").strip() or "America/New_York"),
        poll_active=_int("GCBOT_POLL_ACTIVE", 5),
        poll_idle=_int("GCBOT_POLL_IDLE", 30),
        poll_night=_int("GCBOT_POLL_NIGHT", 60),
        night_tz=ZoneInfo(e.get("GCBOT_NIGHT_TZ", "").strip() or "America/Los_Angeles"),
        night_start=_int("GCBOT_NIGHT_START", 1),
        night_end=_int("GCBOT_NIGHT_END", 7),
        catchup_hours=_int("GCBOT_CATCHUP_HOURS", 12),
        data_dir=data_dir,
        log_level=e.get("GCBOT_LOG_LEVEL", "").strip().upper() or "INFO",
    )

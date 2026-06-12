"""
core/config.py – Config loader. resume_skills added; company lists removed.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

load_dotenv()

_ENV_VAR_RE = re.compile(r"\$\{([^}]+)\}")


def _interpolate(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_VAR_RE.sub(lambda m: os.environ.get(m.group(1), m.group(0)), value)
    if isinstance(value, dict):
        return {k: _interpolate(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_interpolate(i) for i in value]
    return value


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str
    daily_summary_hour: int = 9


@dataclass
class DatabaseConfig:
    url: str
    pool_size: int = 10
    max_overflow: int = 20
    echo: bool = False


@dataclass
class SchedulerConfig:
    interval_hours: int = 3
    max_concurrent_connectors: int = 20


@dataclass
class HttpConfig:
    timeout_seconds: int = 30
    max_retries: int = 3
    retry_delay_seconds: int = 2


@dataclass
class PlaywrightConfig:
    enabled: bool = True
    headless: bool = True
    timeout_ms: int = 30000
    user_agent: str = "Mozilla/5.0"


@dataclass
class Config:
    telegram: TelegramConfig
    database: DatabaseConfig
    scheduler: SchedulerConfig
    http: HttpConfig
    playwright: PlaywrightConfig
    location_filters: list[str] = field(default_factory=list)
    role_filters: list[str] = field(default_factory=list)
    resume_skills: list[str] = field(default_factory=list)
    supplemental_apis: dict = field(default_factory=dict)
    logging: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path = "config.yaml") -> "Config":
        with open(path) as f:
            raw = yaml.safe_load(f)
        raw = _interpolate(raw)
        return cls(
            telegram=TelegramConfig(**raw.get("telegram", {})),
            database=DatabaseConfig(**raw.get("database", {})),
            scheduler=SchedulerConfig(**raw.get("scheduler", {})),
            http=HttpConfig(**raw.get("http", {})),
            playwright=PlaywrightConfig(**raw.get("playwright", {})),
            location_filters=raw.get("location_filters", []),
            role_filters=raw.get("role_filters", []),
            resume_skills=raw.get("resume_skills", []),
            supplemental_apis=raw.get("supplemental_apis", {}),
            logging=raw.get("logging", {}),
        )


_config: Config | None = None


def get_config(path: str | Path = "config.yaml") -> Config:
    global _config
    if _config is None:
        _config = Config.load(path)
    return _config

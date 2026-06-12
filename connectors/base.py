"""
connectors/base.py – Abstract base for all job source connectors.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import aiohttp
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from core.logger import get_logger

logger = get_logger("connector.base")


@dataclass
class JobPosting:
    company: str
    title: str
    location: str
    url: str
    posted_date: str = ""
    employment_type: str = ""
    job_id: str = ""
    connector_type: str = ""

    def to_dict(self) -> dict:
        return {
            "company": self.company,
            "title": self.title,
            "location": self.location,
            "url": self.url,
            "posted_date": self.posted_date,
            "employment_type": self.employment_type,
            "job_id": self.job_id,
            "connector_type": self.connector_type,
        }


@dataclass
class ConnectorResult:
    connector: str
    company: str
    jobs: list[JobPosting] = field(default_factory=list)
    error: str | None = None
    http_status: int | None = None


class BaseConnector(ABC):
    """All connectors must inherit from this class."""

    connector_type: str = "base"
    timeout: int = 30
    max_retries: int = 3

    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
        self.log = get_logger(f"connector.{self.connector_type}")

    @abstractmethod
    async def fetch_jobs(self) -> list[ConnectorResult]:
        """Fetch all jobs from this source. Returns list of ConnectorResult."""
        ...

    async def _get_json(self, url: str, **kwargs) -> Any:
        """HTTP GET with retry and timeout."""
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
            reraise=True,
        ):
            with attempt:
                async with self.session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    **kwargs,
                ) as resp:
                    resp.raise_for_status()
                    return await resp.json(content_type=None)

    async def _get_text(self, url: str, **kwargs) -> str:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
            reraise=True,
        ):
            with attempt:
                async with self.session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    **kwargs,
                ) as resp:
                    resp.raise_for_status()
                    return await resp.text()

    async def _post_json(self, url: str, payload: dict, **kwargs) -> Any:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
            reraise=True,
        ):
            with attempt:
                async with self.session.post(
                    url,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                    **kwargs,
                ) as resp:
                    resp.raise_for_status()
                    return await resp.json(content_type=None)

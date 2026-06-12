"""
notifications/telegram.py – Telegram notifier with resume score support.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

import aiohttp

from core.config import TelegramConfig
from core.logger import get_logger
from storage.models import Job, JobCategory

log = get_logger("notifications.telegram")
_TG_BASE = "https://api.telegram.org/bot{token}/{method}"

_CATEGORY_EMOJI = {
    JobCategory.SOFTWARE_ENGINEERING: "💻",
    JobCategory.AI_ML:                "🤖",
    JobCategory.GENAI:                "✨",
    JobCategory.DATA_ENGINEERING:     "📊",
    JobCategory.QUANT:                "📈",
    JobCategory.SECURITY:             "🔒",
    JobCategory.DEVOPS:               "⚙️",
    JobCategory.INTERNSHIP:           "🎓",
    JobCategory.NEW_GRAD:             "🆕",
    JobCategory.OTHER:                "💼",
}


class TelegramNotifier:
    def __init__(self, config: TelegramConfig):
        self.token = config.bot_token
        self.chat_id = config.chat_id
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        url = _TG_BASE.format(token=self.token, method="sendMessage")
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        session = await self._get_session()
        for attempt in range(3):
            try:
                async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status == 200:
                        return True
                    if resp.status == 429:
                        retry_after = int(resp.headers.get("Retry-After", "5"))
                        await asyncio.sleep(retry_after + 1)
                        continue
                    log.error("tg_send_failed", status=resp.status)
                    return False
            except Exception as exc:
                await asyncio.sleep(2 ** attempt)
        return False

    async def notify_new_job(self, job: Job) -> bool:
        cat_emoji = _CATEGORY_EMOJI.get(job.category, "💼")
        posted = job.posted_date or "Unknown"
        score_line = ""
        if job.resume_score is not None:
            bar = _score_bar(job.resume_score)
            score_line = f"\n🎯 <b>Match:</b> {bar} {job.resume_score:.0f}%"
            if job.missing_skills:
                missing = ", ".join(job.missing_skills[:5])
                score_line += f"\n⚠️ <b>Missing:</b> {_esc(missing)}"

        text = (
            f"🚀 <b>New Job Found</b>  {cat_emoji}\n\n"
            f"🏢 <b>Company:</b> {_esc(job.company)}\n"
            f"💼 <b>Role:</b> {_esc(job.title)}\n"
            f"📍 <b>Location:</b> {_esc(job.location or 'Not specified')}\n"
            f"📅 <b>Posted:</b> {_esc(posted)}"
            f"{score_line}\n\n"
            f"🔗 <a href=\"{job.url}\">Apply Now</a>"
        )
        return await self.send_message(text)

    async def notify_run_summary(self, total_sources: int, total_scanned: int,
                                  new_jobs: int, failed_sources: int) -> bool:
        status = "✅" if failed_sources == 0 else "⚠️"
        text = (
            f"{status} <b>Scan Complete</b>\n\n"
            f"📡 <b>Sources Checked:</b> {total_sources}\n"
            f"🔍 <b>Jobs Scanned:</b> {total_scanned:,}\n"
            f"🆕 <b>New Jobs Found:</b> {new_jobs}\n"
            f"❌ <b>Failed Sources:</b> {failed_sources}"
        )
        return await self.send_message(text)

    async def notify_daily_summary(self, stats: dict) -> bool:
        date_str = datetime.utcnow().strftime("%B %d, %Y")
        top_companies = stats.get("top_companies", [])
        top_str = "\n".join(f"  • {c} ({n})" for c, n in top_companies[:5]) or "  None"
        ats = stats.get("ats_distribution", {})
        ats_str = "  " + " | ".join(f"{k}: {v}" for k, v in list(ats.items())[:5]) if ats else "  N/A"
        text = (
            f"📊 <b>Daily Summary — {date_str}</b>\n\n"
            f"📋 <b>Total Jobs (24h):</b> {stats.get('total', 0):,}\n\n"
            f"🤖 AI/ML: {stats.get('ai_ml', 0)}\n"
            f"💻 SDE: {stats.get('sde', 0)}\n"
            f"📈 Quant: {stats.get('quant', 0)}\n"
            f"🎓 Internships: {stats.get('internships', 0)}\n"
            f"🆕 New Grad: {stats.get('new_grads', 0)}\n\n"
            f"🏆 <b>Top Companies:</b>\n{top_str}\n\n"
            f"🔧 <b>ATS Distribution:</b>\n{ats_str}"
        )
        return await self.send_message(text)

    async def notify_error(self, message: str) -> bool:
        text = f"🔴 <b>Error</b>\n\n<code>{_esc(message[:500])}</code>"
        return await self.send_message(text)


def _score_bar(pct: float) -> str:
    filled = round(pct / 10)
    return "█" * filled + "░" * (10 - filled)


def _esc(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

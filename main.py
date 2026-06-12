"""
main.py – Entry point v2 with DB seeding on first run.
"""

from __future__ import annotations

import asyncio
import signal
import sys
from pathlib import Path

from core.config import get_config
from core.logger import get_logger, setup_logging
from core.scanner import JobScanner
from core.scheduler import JobMonitorScheduler
from core.seeder import seed_companies
from notifications.telegram import TelegramNotifier
from storage.database import create_tables, init_engine
from utils.health import start_health_server

logger = get_logger("main")


async def main():
    config_path = Path("config.yaml")
    if not config_path.exists():
        print("ERROR: config.yaml not found.")
        sys.exit(1)

    config = get_config(config_path)

    log_cfg = config.logging
    setup_logging(
        level=log_cfg.get("level", "INFO"),
        log_file=log_cfg.get("file", "logs/job_monitor.log"),
        max_bytes=log_cfg.get("max_bytes", 10_485_760),
        backup_count=log_cfg.get("backup_count", 5),
    )
    logger.info("job_monitor_starting", version="2.0.0")

    init_engine(config.database.url, pool_size=config.database.pool_size,
                max_overflow=config.database.max_overflow, echo=config.database.echo)
    await create_tables()
    logger.info("database_ready")

    # Seed company registry on first run
    added = await seed_companies()
    if added:
        logger.info("companies_seeded", count=added)

    notifier = TelegramNotifier(config.telegram)
    scanner = JobScanner(config, notifier)
    scheduler = JobMonitorScheduler(config, scanner, notifier)

    health_runner = await start_health_server()

    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def _handle_signal(*_):
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _handle_signal)

    await scheduler.start()
    await notifier.send_message(
        f"🟢 <b>Job Monitor v2 started.</b>\n"
        f"Monitoring <b>{added if added else '~'} companies</b> seeded. "
        f"Scanning every <b>{config.scheduler.interval_hours}h</b>."
    )

    await stop_event.wait()
    await scheduler.stop()
    await health_runner.cleanup()
    logger.info("job_monitor_stopped")


if __name__ == "__main__":
    asyncio.run(main())

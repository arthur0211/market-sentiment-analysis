#!/usr/bin/env python3
"""Scheduler for hourly pipeline execution."""

import asyncio
import signal
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from croniter import croniter

from market_sentiment.config.settings import get_settings
from market_sentiment.graphs.ingestion_graph import run_pipeline
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import setup_logging, get_logger

logger = get_logger(__name__)


class PipelineScheduler:
    """Scheduler for running the pipeline at regular intervals."""

    def __init__(
        self,
        cron_expression: str = "0 * * * *",  # Every hour at minute 0
        run_on_start: bool = True,
    ) -> None:
        """Initialize scheduler.

        Args:
            cron_expression: Cron expression for scheduling
            run_on_start: Whether to run immediately on start
        """
        self.cron_expression = cron_expression
        self.run_on_start = run_on_start
        self._running = False
        self._database: Database | None = None

        logger.info(
            "scheduler_initialized",
            cron=cron_expression,
            run_on_start=run_on_start,
        )

    async def start(self) -> None:
        """Start the scheduler."""
        self._running = True

        # Initialize database
        settings = get_settings()
        settings.ensure_directories()
        self._database = Database()

        logger.info("scheduler_started")

        # Run immediately if configured
        if self.run_on_start:
            await self._run_pipeline()

        # Schedule loop
        while self._running:
            try:
                await self._wait_for_next_run()
                if self._running:
                    await self._run_pipeline()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("scheduler_error", error=str(e))
                # Wait before retrying
                await asyncio.sleep(60)

        logger.info("scheduler_stopped")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._database:
            self._database.close()

    async def _wait_for_next_run(self) -> None:
        """Wait until next scheduled run."""
        now = datetime.now()
        cron = croniter(self.cron_expression, now)
        next_run = cron.get_next(datetime)

        wait_seconds = (next_run - now).total_seconds()

        logger.info(
            "waiting_for_next_run",
            next_run=next_run.isoformat(),
            wait_seconds=int(wait_seconds),
        )

        # Wait in chunks to allow for cancellation
        while wait_seconds > 0 and self._running:
            sleep_time = min(wait_seconds, 60)  # Check every minute
            await asyncio.sleep(sleep_time)
            wait_seconds -= sleep_time

    async def _run_pipeline(self) -> None:
        """Execute the pipeline."""
        settings = get_settings()
        since = datetime.now(timezone.utc) - timedelta(
            minutes=settings.pipeline_interval_minutes
        )

        logger.info(
            "pipeline_execution_starting",
            since=since.isoformat(),
        )

        try:
            result = await run_pipeline(since=since, database=self._database)

            snapshot = result.get("snapshot")
            errors = result.get("errors", [])

            logger.info(
                "pipeline_execution_completed",
                snapshot_id=snapshot.snapshot_id if snapshot else None,
                documents=len(result.get("documents", [])),
                signals=len(result.get("valid_signals", [])),
                errors=len(errors),
            )

            if errors:
                for error in errors[:5]:  # Log first 5 errors
                    logger.warning("pipeline_error", error=error)

        except Exception as e:
            logger.error("pipeline_execution_failed", error=str(e))
            raise


async def main() -> None:
    """Main entry point."""
    setup_logging()

    scheduler = PipelineScheduler(
        cron_expression="0 * * * *",  # Every hour
        run_on_start=True,
    )

    # Handle signals
    loop = asyncio.get_event_loop()

    def signal_handler():
        logger.info("shutdown_signal_received")
        asyncio.create_task(scheduler.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, signal_handler)

    await scheduler.start()


if __name__ == "__main__":
    asyncio.run(main())



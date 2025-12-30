"""Coordinator Agent for orchestrating the pipeline."""

from datetime import datetime, timezone, timedelta
from typing import Any
import uuid

from market_sentiment.schemas.document_signal import DocumentSignal
from market_sentiment.schemas.source_registry import SourceRegistry
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import get_logger
from market_sentiment.utils.metrics import MetricsCollector

logger = get_logger(__name__)


class CoordinatorAgent:
    """Coordinates the ingestion pipeline execution."""

    def __init__(
        self,
        registry: SourceRegistry | None = None,
        database: Database | None = None,
        metrics: MetricsCollector | None = None,
    ) -> None:
        """Initialize Coordinator Agent.

        Args:
            registry: Source registry configuration
            database: Database instance
            metrics: Metrics collector
        """
        self.registry = registry
        self.database = database
        self.metrics = metrics or MetricsCollector()

        self._run_id: str | None = None
        self._since_timestamp: datetime | None = None

        logger.info("coordinator_initialized")

    def start_run(self, since: datetime | None = None) -> str:
        """Start a new pipeline run.

        Args:
            since: Timestamp to fetch documents from (defaults to 1 hour ago)

        Returns:
            Run ID
        """
        self._run_id = f"run-{uuid.uuid4().hex[:8]}"
        self._since_timestamp = since or (datetime.now(timezone.utc) - timedelta(hours=1))

        self.metrics.start_run(self._run_id)

        if self.database:
            self.database.start_pipeline_run(self._run_id)

        logger.info(
            "pipeline_run_started",
            run_id=self._run_id,
            since=self._since_timestamp.isoformat(),
        )

        return self._run_id

    def end_run(
        self,
        status: str = "completed",
        documents_processed: int = 0,
        signals_extracted: int = 0,
        errors: list[str] | None = None,
    ) -> dict[str, Any]:
        """End the current pipeline run.

        Args:
            status: Run status
            documents_processed: Total documents processed
            signals_extracted: Total signals extracted
            errors: List of errors

        Returns:
            Run summary
        """
        pipeline_metrics = self.metrics.end_run()

        if self.database and self._run_id:
            self.database.complete_pipeline_run(
                run_id=self._run_id,
                status=status,
                documents_processed=documents_processed,
                signals_extracted=signals_extracted,
                errors=errors,
                metrics=pipeline_metrics.to_dict() if pipeline_metrics else None,
            )

        summary = {
            "run_id": self._run_id,
            "status": status,
            "since": self._since_timestamp.isoformat() if self._since_timestamp else None,
            "documents_processed": documents_processed,
            "signals_extracted": signals_extracted,
            "errors": errors or [],
        }

        logger.info("pipeline_run_completed", **summary)

        self._run_id = None
        self._since_timestamp = None

        return summary

    @property
    def run_id(self) -> str | None:
        """Get current run ID."""
        return self._run_id

    @property
    def since_timestamp(self) -> datetime | None:
        """Get current since timestamp."""
        return self._since_timestamp

    def get_enabled_sources(self) -> list[str]:
        """Get list of enabled source IDs.

        Returns:
            List of source identifiers
        """
        if self.registry is None:
            # Return default sources
            return [
                "sec_edgar",
                "fed_press",
                "bls_releases",
                "bea_releases",
                "cboe_vix",
            ]

        return [s.source_id for s in self.registry.get_enabled_sources()]

    def should_retry(self, source_id: str, attempt: int) -> bool:
        """Check if source should be retried.

        Args:
            source_id: Source identifier
            attempt: Current attempt number (1-based)

        Returns:
            True if should retry
        """
        from market_sentiment.config.settings import get_settings
        settings = get_settings()
        return attempt < settings.max_retries_per_source

    def record_source_result(
        self,
        source_id: str,
        documents: list[DocumentSignal],
        error: str | None = None,
    ) -> None:
        """Record result from a source.

        Args:
            source_id: Source identifier
            documents: Documents fetched
            error: Error if any
        """
        if error:
            logger.warning(
                "source_failed",
                source_id=source_id,
                error=error,
            )
        else:
            logger.info(
                "source_completed",
                source_id=source_id,
                documents=len(documents),
            )



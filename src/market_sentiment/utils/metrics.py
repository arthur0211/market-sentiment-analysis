"""Metrics collection for pipeline observability."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SourceMetrics:
    """Metrics for a single source."""

    source_id: str
    fetch_count: int = 0
    success_count: int = 0
    error_count: int = 0
    documents_ingested: int = 0
    duplicates_skipped: int = 0
    total_fetch_time_ms: float = 0.0
    last_fetch_at: datetime | None = None
    last_error: str | None = None

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.fetch_count == 0:
            return 0.0
        return self.success_count / self.fetch_count

    @property
    def avg_fetch_time_ms(self) -> float:
        """Calculate average fetch time."""
        if self.fetch_count == 0:
            return 0.0
        return self.total_fetch_time_ms / self.fetch_count

    @property
    def dedup_rate(self) -> float:
        """Calculate deduplication rate."""
        total = self.documents_ingested + self.duplicates_skipped
        if total == 0:
            return 0.0
        return self.duplicates_skipped / total


@dataclass
class PipelineMetrics:
    """Metrics for a complete pipeline run."""

    run_id: str
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    source_metrics: dict[str, SourceMetrics] = field(default_factory=dict)
    documents_processed: int = 0
    signals_extracted: int = 0
    drivers_with_evidence: int = 0
    drivers_rejected: int = 0
    snapshot_generated: bool = False
    errors: list[str] = field(default_factory=list)

    @property
    def duration_seconds(self) -> float | None:
        """Calculate pipeline duration."""
        if self.completed_at is None:
            return None
        return (self.completed_at - self.started_at).total_seconds()

    @property
    def evidence_rate(self) -> float:
        """Calculate rate of drivers with valid evidence."""
        total = self.drivers_with_evidence + self.drivers_rejected
        if total == 0:
            return 0.0
        return self.drivers_with_evidence / total

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for logging/storage."""
        return {
            "run_id": self.run_id,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "documents_processed": self.documents_processed,
            "signals_extracted": self.signals_extracted,
            "drivers_with_evidence": self.drivers_with_evidence,
            "drivers_rejected": self.drivers_rejected,
            "evidence_rate": self.evidence_rate,
            "snapshot_generated": self.snapshot_generated,
            "errors": self.errors,
            "sources": {
                source_id: {
                    "fetch_count": m.fetch_count,
                    "success_rate": m.success_rate,
                    "documents_ingested": m.documents_ingested,
                    "dedup_rate": m.dedup_rate,
                    "avg_fetch_time_ms": m.avg_fetch_time_ms,
                }
                for source_id, m in self.source_metrics.items()
            },
        }


class MetricsCollector:
    """Collects and manages pipeline metrics."""

    def __init__(self) -> None:
        """Initialize metrics collector."""
        self._current_run: PipelineMetrics | None = None
        self._history: list[PipelineMetrics] = []

    def start_run(self, run_id: str) -> PipelineMetrics:
        """Start a new pipeline run.

        Args:
            run_id: Unique identifier for this run

        Returns:
            New PipelineMetrics instance
        """
        self._current_run = PipelineMetrics(run_id=run_id)
        logger.info("pipeline_run_started", run_id=run_id)
        return self._current_run

    def end_run(self) -> PipelineMetrics | None:
        """End the current pipeline run.

        Returns:
            Completed PipelineMetrics or None if no run active
        """
        if self._current_run is None:
            return None

        self._current_run.completed_at = datetime.now(timezone.utc)
        self._history.append(self._current_run)

        logger.info(
            "pipeline_run_completed",
            run_id=self._current_run.run_id,
            duration_seconds=self._current_run.duration_seconds,
            documents_processed=self._current_run.documents_processed,
            evidence_rate=self._current_run.evidence_rate,
        )

        result = self._current_run
        self._current_run = None
        return result

    def get_source_metrics(self, source_id: str) -> SourceMetrics:
        """Get or create metrics for a source.

        Args:
            source_id: Source identifier

        Returns:
            SourceMetrics instance
        """
        if self._current_run is None:
            raise RuntimeError("No active pipeline run")

        if source_id not in self._current_run.source_metrics:
            self._current_run.source_metrics[source_id] = SourceMetrics(source_id=source_id)

        return self._current_run.source_metrics[source_id]

    def record_fetch(
        self,
        source_id: str,
        success: bool,
        duration_ms: float,
        documents: int = 0,
        duplicates: int = 0,
        error: str | None = None,
    ) -> None:
        """Record a fetch operation.

        Args:
            source_id: Source identifier
            success: Whether fetch was successful
            duration_ms: Fetch duration in milliseconds
            documents: Number of documents ingested
            duplicates: Number of duplicates skipped
            error: Error message if failed
        """
        metrics = self.get_source_metrics(source_id)
        metrics.fetch_count += 1
        metrics.total_fetch_time_ms += duration_ms
        metrics.last_fetch_at = datetime.now(timezone.utc)

        if success:
            metrics.success_count += 1
            metrics.documents_ingested += documents
            metrics.duplicates_skipped += duplicates
        else:
            metrics.error_count += 1
            metrics.last_error = error
            if self._current_run and error:
                self._current_run.errors.append(f"{source_id}: {error}")

        logger.debug(
            "fetch_recorded",
            source_id=source_id,
            success=success,
            duration_ms=duration_ms,
            documents=documents,
        )

    def record_extraction(self, signals: int, drivers_valid: int, drivers_rejected: int) -> None:
        """Record extraction results.

        Args:
            signals: Number of signals extracted
            drivers_valid: Number of valid drivers (with evidence)
            drivers_rejected: Number of rejected drivers (missing evidence)
        """
        if self._current_run is None:
            return

        self._current_run.signals_extracted += signals
        self._current_run.drivers_with_evidence += drivers_valid
        self._current_run.drivers_rejected += drivers_rejected

    @property
    def current_run(self) -> PipelineMetrics | None:
        """Get current active run."""
        return self._current_run

    @property
    def history(self) -> list[PipelineMetrics]:
        """Get run history."""
        return self._history.copy()



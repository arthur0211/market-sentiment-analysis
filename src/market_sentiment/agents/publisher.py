"""Publisher Agent for persisting and publishing snapshots."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from market_sentiment.schemas.snapshot import MarketSnapshot
from market_sentiment.schemas.document_signal import ExtractedSignal
from market_sentiment.storage.database import Database
from market_sentiment.storage.persistence import PersistenceLayer
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


class PublisherAgent:
    """Agent for publishing snapshots and signals."""

    def __init__(
        self,
        database: Database | None = None,
        persistence: PersistenceLayer | None = None,
    ) -> None:
        """Initialize Publisher Agent.

        Args:
            database: Database instance
            persistence: Persistence layer for Parquet export
        """
        self.database = database or Database()
        self.persistence = persistence or PersistenceLayer(database=self.database)

        self._published_count = 0

        logger.info("publisher_initialized")

    def publish(
        self,
        snapshot: MarketSnapshot,
        signals: list[ExtractedSignal] | None = None,
    ) -> dict[str, Any]:
        """Publish a snapshot and associated signals.

        Args:
            snapshot: Market snapshot to publish
            signals: Optional signals to persist

        Returns:
            Publication result with paths
        """
        result: dict[str, Any] = {
            "snapshot_id": snapshot.snapshot_id,
            "timestamp": snapshot.timestamp.isoformat(),
            "published": False,
            "paths": {},
        }

        try:
            # Save snapshot to database and Parquet
            parquet_path = self.persistence.save_snapshot(snapshot)
            result["paths"]["snapshot_parquet"] = str(parquet_path)

            # Persist signals if provided
            if signals:
                self._persist_signals(signals)
                result["signals_persisted"] = len(signals)

            result["published"] = True
            self._published_count += 1

            logger.info(
                "snapshot_published",
                snapshot_id=snapshot.snapshot_id,
                sentiment_index=snapshot.sentiment_index,
                signals=len(signals) if signals else 0,
            )

        except Exception as e:
            logger.error(
                "publish_failed",
                snapshot_id=snapshot.snapshot_id,
                error=str(e),
            )
            result["error"] = str(e)

        return result

    def _persist_signals(self, signals: list[ExtractedSignal]) -> None:
        """Persist signals to database.

        Args:
            signals: Signals to persist
        """
        for signal in signals:
            try:
                # Insert signal
                self.database.insert_signal(
                    signal_id=signal.signal_id,
                    doc_id=signal.doc_id,
                    source_id=signal.source_id,
                    published_at=signal.published_at,
                    sentiment_label=signal.sentiment.label.value,
                    sentiment_score=signal.sentiment.score,
                    sentiment_confidence=signal.sentiment.confidence,
                    time_horizon=signal.time_horizon.value,
                    summary=signal.summary,
                    is_valid=signal.is_valid,
                    rejection_reason=signal.rejection_reason,
                )

                # Insert drivers
                for i, driver in enumerate(signal.key_drivers):
                    self.database.insert_driver(
                        driver_id=f"{signal.signal_id}-d{i:02d}",
                        signal_id=signal.signal_id,
                        driver_text=driver.driver,
                        snippet=driver.snippet,
                        evidence_url=driver.evidence_url,
                        evidence_level=driver.evidence_level.value,
                    )

            except Exception as e:
                logger.warning(
                    "signal_persist_failed",
                    signal_id=signal.signal_id,
                    error=str(e),
                )

    def get_latest_snapshot(self) -> MarketSnapshot | None:
        """Get the most recent snapshot.

        Returns:
            Latest snapshot or None
        """
        return self.persistence.get_latest_snapshot()

    def get_snapshot_history(
        self, hours: int = 24
    ) -> list[dict[str, Any]]:
        """Get snapshot history for charts.

        Args:
            hours: Hours of history

        Returns:
            List of simplified snapshot data
        """
        return self.persistence.get_snapshot_history(hours=hours)

    def export_signals(
        self, since: datetime, output_dir: Path | None = None
    ) -> Path:
        """Export signals to Parquet.

        Args:
            since: Start timestamp
            output_dir: Output directory

        Returns:
            Path to exported file
        """
        output_path = None
        if output_dir:
            output_path = output_dir / f"signals_{since.strftime('%Y%m%d_%H%M')}.parquet"

        return self.persistence.export_signals_to_parquet(
            since=since,
            output_path=output_path,
        )

    def notify_update(self, snapshot: MarketSnapshot) -> None:
        """Notify listeners of snapshot update.

        This is a hook for future implementations (websocket, webhook, etc.)

        Args:
            snapshot: Updated snapshot
        """
        logger.debug(
            "update_notification",
            snapshot_id=snapshot.snapshot_id,
            sentiment_index=snapshot.sentiment_index,
        )
        # Future: implement webhook/websocket notification

    def cleanup_old_data(self, days_to_keep: int = 30) -> dict[str, int]:
        """Clean up old data.

        Args:
            days_to_keep: Days of data to retain

        Returns:
            Cleanup statistics
        """
        deleted_snapshots = self.persistence.cleanup_old_snapshots(days_to_keep)

        logger.info(
            "cleanup_completed",
            deleted_snapshots=deleted_snapshots,
            days_kept=days_to_keep,
        )

        return {
            "deleted_snapshots": deleted_snapshots,
            "days_kept": days_to_keep,
        }

    @property
    def stats(self) -> dict[str, int]:
        """Get publishing statistics."""
        return {
            "published": self._published_count,
        }

    def reset_stats(self) -> None:
        """Reset publishing statistics."""
        self._published_count = 0



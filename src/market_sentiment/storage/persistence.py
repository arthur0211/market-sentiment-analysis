"""Persistence layer for Parquet export and snapshot management."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from market_sentiment.config.settings import get_settings
from market_sentiment.schemas.snapshot import MarketSnapshot
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


class PersistenceLayer:
    """Handles persistence of snapshots and data export."""

    def __init__(
        self,
        database: Database | None = None,
        snapshots_dir: Path | None = None,
    ) -> None:
        """Initialize persistence layer.

        Args:
            database: Database instance (creates new if None)
            snapshots_dir: Directory for Parquet snapshots
        """
        self.db = database or Database()

        if snapshots_dir is None:
            settings = get_settings()
            snapshots_dir = settings.data_dir / "snapshots"

        self.snapshots_dir = Path(snapshots_dir)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)

        logger.info("persistence_initialized", snapshots_dir=str(self.snapshots_dir))

    def save_snapshot(self, snapshot: MarketSnapshot) -> Path:
        """Save snapshot to database and Parquet.

        Args:
            snapshot: MarketSnapshot to save

        Returns:
            Path to saved Parquet file
        """
        # Save to database
        self.db.insert_snapshot(snapshot.to_dict_for_storage())

        # Export to Parquet
        parquet_path = self._export_snapshot_parquet(snapshot)

        logger.info(
            "snapshot_saved",
            snapshot_id=snapshot.snapshot_id,
            parquet_path=str(parquet_path),
        )

        return parquet_path

    def _export_snapshot_parquet(self, snapshot: MarketSnapshot) -> Path:
        """Export snapshot to Parquet file.

        Args:
            snapshot: Snapshot to export

        Returns:
            Path to Parquet file
        """
        # Create directory structure: snapshots/YYYY/MM/
        date_path = self.snapshots_dir / snapshot.timestamp.strftime("%Y/%m")
        date_path.mkdir(parents=True, exist_ok=True)

        # File name: snapshot_YYYYMMDD-HHMM.parquet
        filename = f"snapshot_{snapshot.snapshot_id}.parquet"
        filepath = date_path / filename

        # Convert to DataFrame
        data = {
            "snapshot_id": [snapshot.snapshot_id],
            "timestamp": [snapshot.timestamp],
            "sentiment_index": [snapshot.sentiment_index],
            "sentiment_change_1h": [snapshot.sentiment_change_1h],
            "sentiment_change_24h": [snapshot.sentiment_change_24h],
            "vix_level": [snapshot.regime.vix_level],
            "vix_regime": [snapshot.regime.vix_regime.value],
            "fear_greed_lite": [snapshot.regime.fear_greed_lite],
            "documents_analyzed": [snapshot.documents_analyzed],
            "signals_extracted": [snapshot.signals_extracted],
            "sources_covered": [snapshot.sources_covered],
            "top_themes": [json.dumps([t.model_dump() for t in snapshot.top_themes])],
            "top_drivers": [json.dumps([d.model_dump(mode="json") for d in snapshot.top_drivers])],
            "profile_sentiments": [json.dumps([p.model_dump(mode="json") for p in snapshot.profile_sentiments])],
            "sentiment_divergence": [snapshot.sentiment_divergence],
        }

        df = pd.DataFrame(data)
        table = pa.Table.from_pandas(df)
        pq.write_table(table, filepath)

        return filepath

    def load_snapshot(self, snapshot_id: str) -> MarketSnapshot | None:
        """Load snapshot from database.

        Args:
            snapshot_id: Snapshot identifier

        Returns:
            MarketSnapshot or None if not found
        """
        result = self.db.conn.execute(
            "SELECT * FROM snapshots WHERE snapshot_id = ?", [snapshot_id]
        ).fetchone()

        if result is None:
            return None

        columns = [desc[0] for desc in self.db.conn.description]
        data = dict(zip(columns, result))

        return self._dict_to_snapshot(data)

    def get_latest_snapshot(self) -> MarketSnapshot | None:
        """Get the most recent snapshot.

        Returns:
            Latest MarketSnapshot or None
        """
        data = self.db.get_latest_snapshot()
        if data is None:
            return None

        return self._dict_to_snapshot(data)

    def get_snapshot_history(
        self, hours: int = 24
    ) -> list[dict[str, Any]]:
        """Get snapshot history for time series display.

        Args:
            hours: Number of hours of history

        Returns:
            List of simplified snapshot dicts for plotting
        """
        from datetime import timedelta

        end = datetime.now(timezone.utc)
        start = end - timedelta(hours=hours)

        snapshots = self.db.get_snapshots_range(start, end)

        # Simplify for plotting
        return [
            {
                "timestamp": s["timestamp"],
                "sentiment_index": s["sentiment_index"],
                "vix_level": s.get("vix_level"),
                "fear_greed_lite": s.get("fear_greed_lite"),
            }
            for s in snapshots
        ]

    def _dict_to_snapshot(self, data: dict[str, Any]) -> MarketSnapshot:
        """Convert database dict to MarketSnapshot.

        Args:
            data: Database row as dict

        Returns:
            MarketSnapshot instance
        """
        from market_sentiment.schemas.snapshot import (
            RegimeData,
            VIXRegime,
            TopTheme,
            TopDriver,
            ProfileSentiment,
        )

        # Parse regime
        vix_regime = VIXRegime(data.get("vix_regime", "normal"))
        regime = RegimeData(
            vix_level=data.get("vix_level", 20.0),
            vix_regime=vix_regime,
            fear_greed_lite=data.get("fear_greed_lite", 50.0),
        )

        # Parse themes and drivers
        top_themes = []
        if data.get("top_themes_json"):
            themes_data = data["top_themes_json"]
            if isinstance(themes_data, str):
                themes_data = json.loads(themes_data)
            top_themes = [TopTheme(**t) for t in themes_data]

        top_drivers = []
        if data.get("top_drivers_json"):
            drivers_data = data["top_drivers_json"]
            if isinstance(drivers_data, str):
                drivers_data = json.loads(drivers_data)
            for d in drivers_data:
                # Ensure datetime is properly parsed
                if "first_seen_at" in d and isinstance(d["first_seen_at"], str):
                    # Handle various datetime formats
                    ts = d["first_seen_at"]
                    if "+00" in ts and not ts.endswith(":00"):
                        ts = ts.replace("+00", "+00:00")
                    d["first_seen_at"] = datetime.fromisoformat(ts)
                top_drivers.append(TopDriver(**d))

        # Parse profile sentiments
        profile_sentiments = []
        profile_data = data.get("profile_sentiments_json") or data.get("profile_sentiments")
        if profile_data:
            if isinstance(profile_data, str):
                profile_data = json.loads(profile_data)
            for p in profile_data:
                # Parse nested top_drivers in profile
                if "top_drivers" in p:
                    parsed_drivers = []
                    for d in p["top_drivers"]:
                        if "first_seen_at" in d and isinstance(d["first_seen_at"], str):
                            ts = d["first_seen_at"]
                            if "+00" in ts and not ts.endswith(":00"):
                                ts = ts.replace("+00", "+00:00")
                            d["first_seen_at"] = datetime.fromisoformat(ts)
                        parsed_drivers.append(TopDriver(**d))
                    p["top_drivers"] = parsed_drivers
                profile_sentiments.append(ProfileSentiment(**p))

        return MarketSnapshot(
            snapshot_id=data["snapshot_id"],
            timestamp=data["timestamp"],
            sentiment_index=data["sentiment_index"],
            sentiment_change_1h=data.get("sentiment_change_1h", 0.0),
            sentiment_change_24h=data.get("sentiment_change_24h", 0.0),
            regime=regime,
            top_themes=top_themes,
            top_drivers=top_drivers,
            documents_analyzed=data.get("documents_analyzed", 0),
            signals_extracted=data.get("signals_extracted", 0),
            sources_covered=data.get("sources_covered", 0),
            profile_sentiments=profile_sentiments,
            sentiment_divergence=data.get("sentiment_divergence", 0.0),
        )

    def export_signals_to_parquet(
        self, since: datetime, output_path: Path | None = None
    ) -> Path:
        """Export signals to Parquet for analysis.

        Args:
            since: Start timestamp
            output_path: Optional output path

        Returns:
            Path to exported Parquet file
        """
        signals = self.db.get_signals_since(since, valid_only=True, limit=10000)

        if not signals:
            logger.warning("no_signals_to_export")
            # Create empty file
            output_path = output_path or (
                self.snapshots_dir / f"signals_{since.strftime('%Y%m%d')}.parquet"
            )
            pd.DataFrame().to_parquet(output_path)
            return output_path

        df = pd.DataFrame(signals)
        output_path = output_path or (
            self.snapshots_dir / f"signals_{since.strftime('%Y%m%d')}.parquet"
        )

        df.to_parquet(output_path, index=False)

        logger.info(
            "signals_exported",
            count=len(signals),
            path=str(output_path),
        )

        return output_path

    def cleanup_old_snapshots(self, days_to_keep: int = 30) -> int:
        """Clean up old Parquet snapshots.

        Args:
            days_to_keep: Number of days to retain

        Returns:
            Number of files deleted
        """
        from datetime import timedelta
        import shutil

        cutoff = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        deleted = 0

        for year_dir in self.snapshots_dir.iterdir():
            if not year_dir.is_dir():
                continue

            for month_dir in year_dir.iterdir():
                if not month_dir.is_dir():
                    continue

                for parquet_file in month_dir.glob("*.parquet"):
                    # Extract date from filename
                    try:
                        # Format: snapshot_YYYYMMDD-HHMM.parquet
                        date_str = parquet_file.stem.split("_")[1].split("-")[0]
                        file_date = datetime.strptime(date_str, "%Y%m%d")
                        file_date = file_date.replace(tzinfo=timezone.utc)

                        if file_date < cutoff:
                            parquet_file.unlink()
                            deleted += 1
                    except (IndexError, ValueError):
                        continue

        if deleted > 0:
            logger.info("snapshots_cleaned", deleted=deleted, days_kept=days_to_keep)

        return deleted


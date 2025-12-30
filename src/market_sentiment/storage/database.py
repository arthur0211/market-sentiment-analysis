"""DuckDB database interface for Market Sentiment Analysis."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

from market_sentiment.config.settings import get_settings
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)

# SQL schema definitions
SCHEMA_SQL = """
-- Documents table: raw ingested documents
CREATE TABLE IF NOT EXISTS documents (
    doc_id VARCHAR PRIMARY KEY,
    source_id VARCHAR NOT NULL,
    published_at TIMESTAMP NOT NULL,
    ingested_at TIMESTAMP NOT NULL,
    url VARCHAR,
    title VARCHAR NOT NULL,
    raw_content TEXT NOT NULL,
    normalized_content TEXT,
    dedup_hash VARCHAR,
    language VARCHAR DEFAULT 'en',
    word_count INTEGER DEFAULT 0
);

-- Signals table: extracted signals from documents
CREATE TABLE IF NOT EXISTS signals (
    signal_id VARCHAR PRIMARY KEY,
    doc_id VARCHAR NOT NULL REFERENCES documents(doc_id),
    source_id VARCHAR NOT NULL,
    published_at TIMESTAMP NOT NULL,
    extracted_at TIMESTAMP NOT NULL,
    sentiment_label VARCHAR NOT NULL,
    sentiment_score FLOAT NOT NULL,
    sentiment_confidence FLOAT NOT NULL,
    time_horizon VARCHAR NOT NULL,
    summary TEXT,
    is_valid BOOLEAN DEFAULT TRUE,
    rejection_reason VARCHAR
);

-- Entities table: extracted entities
CREATE TABLE IF NOT EXISTS entities (
    entity_id VARCHAR PRIMARY KEY,
    signal_id VARCHAR NOT NULL REFERENCES signals(signal_id),
    entity_type VARCHAR NOT NULL,
    entity_value VARCHAR NOT NULL,
    confidence FLOAT DEFAULT 1.0
);

-- Drivers table: key drivers with evidence (snippet is NOT NULL)
CREATE TABLE IF NOT EXISTS drivers (
    driver_id VARCHAR PRIMARY KEY,
    signal_id VARCHAR NOT NULL REFERENCES signals(signal_id),
    driver_text VARCHAR NOT NULL,
    snippet TEXT NOT NULL,
    evidence_url VARCHAR,
    evidence_level VARCHAR DEFAULT 'paraphrase'
);

-- Snapshots table: aggregated market snapshots
CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id VARCHAR PRIMARY KEY,
    timestamp TIMESTAMP NOT NULL,
    sentiment_index FLOAT NOT NULL,
    sentiment_change_1h FLOAT DEFAULT 0.0,
    sentiment_change_24h FLOAT DEFAULT 0.0,
    vix_level FLOAT,
    vix_regime VARCHAR,
    fear_greed_lite FLOAT,
    documents_analyzed INTEGER DEFAULT 0,
    signals_extracted INTEGER DEFAULT 0,
    sources_covered INTEGER DEFAULT 0,
    top_themes_json JSON,
    top_drivers_json JSON,
    profile_sentiments_json JSON,
    sentiment_divergence FLOAT DEFAULT 0.0
);

-- Pipeline runs table: execution history
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id VARCHAR PRIMARY KEY,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    status VARCHAR DEFAULT 'running',
    documents_processed INTEGER DEFAULT 0,
    signals_extracted INTEGER DEFAULT 0,
    errors_json JSON,
    metrics_json JSON
);

-- VIX history table: cached VIX data
CREATE TABLE IF NOT EXISTS vix_history (
    date DATE PRIMARY KEY,
    open_price FLOAT,
    high_price FLOAT,
    low_price FLOAT,
    close_price FLOAT,
    fetched_at TIMESTAMP NOT NULL
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source_id);
CREATE INDEX IF NOT EXISTS idx_documents_published ON documents(published_at);
CREATE INDEX IF NOT EXISTS idx_signals_doc ON signals(doc_id);
CREATE INDEX IF NOT EXISTS idx_signals_source ON signals(source_id);
CREATE INDEX IF NOT EXISTS idx_signals_published ON signals(published_at);
CREATE INDEX IF NOT EXISTS idx_snapshots_timestamp ON snapshots(timestamp);
CREATE INDEX IF NOT EXISTS idx_drivers_signal ON drivers(signal_id);
"""


class Database:
    """DuckDB database interface."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        """Initialize database connection.

        Args:
            db_path: Path to database file. If None, uses settings.
        """
        if db_path is None:
            settings = get_settings()
            db_path = settings.database_path

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._conn: duckdb.DuckDBPyConnection | None = None
        logger.info("database_initialized", path=str(self.db_path))

    @property
    def conn(self) -> duckdb.DuckDBPyConnection:
        """Get database connection, creating if needed."""
        if self._conn is None:
            self._conn = duckdb.connect(str(self.db_path))
            self._init_schema()
        return self._conn

    def _init_schema(self) -> None:
        """Initialize database schema."""
        self.conn.execute(SCHEMA_SQL)
        logger.debug("schema_initialized")

    def close(self) -> None:
        """Close database connection."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            logger.debug("database_closed")

    def __enter__(self) -> "Database":
        """Context manager entry."""
        return self

    def __exit__(self, *args: Any) -> None:
        """Context manager exit."""
        self.close()

    # Document operations
    def insert_document(
        self,
        doc_id: str,
        source_id: str,
        published_at: datetime,
        title: str,
        raw_content: str,
        url: str | None = None,
        normalized_content: str | None = None,
        dedup_hash: str | None = None,
    ) -> bool:
        """Insert a document if not already exists.

        Returns:
            True if inserted, False if duplicate
        """
        try:
            self.conn.execute(
                """
                INSERT INTO documents (
                    doc_id, source_id, published_at, ingested_at, url, 
                    title, raw_content, normalized_content, dedup_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    doc_id,
                    source_id,
                    published_at,
                    datetime.now(timezone.utc),
                    url,
                    title,
                    raw_content,
                    normalized_content,
                    dedup_hash,
                ],
            )
            return True
        except duckdb.ConstraintException:
            logger.debug("document_duplicate", doc_id=doc_id)
            return False

    def document_exists(self, doc_id: str) -> bool:
        """Check if document exists."""
        result = self.conn.execute(
            "SELECT 1 FROM documents WHERE doc_id = ?", [doc_id]
        ).fetchone()
        return result is not None

    def get_documents_since(
        self, since: datetime, source_id: str | None = None, limit: int = 1000
    ) -> list[dict[str, Any]]:
        """Get documents since a timestamp.

        Args:
            since: Start timestamp
            source_id: Optional source filter
            limit: Maximum documents to return

        Returns:
            List of document dictionaries
        """
        if source_id:
            result = self.conn.execute(
                """
                SELECT * FROM documents 
                WHERE published_at >= ? AND source_id = ?
                ORDER BY published_at DESC
                LIMIT ?
                """,
                [since, source_id, limit],
            )
        else:
            result = self.conn.execute(
                """
                SELECT * FROM documents 
                WHERE published_at >= ?
                ORDER BY published_at DESC
                LIMIT ?
                """,
                [since, limit],
            )

        columns = [desc[0] for desc in result.description]
        return [dict(zip(columns, row)) for row in result.fetchall()]

    # Signal operations
    def insert_signal(
        self,
        signal_id: str,
        doc_id: str,
        source_id: str,
        published_at: datetime,
        sentiment_label: str,
        sentiment_score: float,
        sentiment_confidence: float,
        time_horizon: str,
        summary: str | None = None,
        is_valid: bool = True,
        rejection_reason: str | None = None,
    ) -> None:
        """Insert an extracted signal."""
        self.conn.execute(
            """
            INSERT INTO signals (
                signal_id, doc_id, source_id, published_at, extracted_at,
                sentiment_label, sentiment_score, sentiment_confidence,
                time_horizon, summary, is_valid, rejection_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                signal_id,
                doc_id,
                source_id,
                published_at,
                datetime.now(timezone.utc),
                sentiment_label,
                sentiment_score,
                sentiment_confidence,
                time_horizon,
                summary,
                is_valid,
                rejection_reason,
            ],
        )

    def insert_driver(
        self,
        driver_id: str,
        signal_id: str,
        driver_text: str,
        snippet: str,
        evidence_url: str | None = None,
        evidence_level: str = "paraphrase",
    ) -> None:
        """Insert a key driver with evidence."""
        self.conn.execute(
            """
            INSERT INTO drivers (
                driver_id, signal_id, driver_text, snippet, 
                evidence_url, evidence_level
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [driver_id, signal_id, driver_text, snippet, evidence_url, evidence_level],
        )

    def get_signals_since(
        self, since: datetime, valid_only: bool = True, limit: int = 1000
    ) -> list[dict[str, Any]]:
        """Get signals since a timestamp."""
        query = """
            SELECT s.*, d.driver_text, d.snippet, d.evidence_url
            FROM signals s
            LEFT JOIN drivers d ON s.signal_id = d.signal_id
            WHERE s.published_at >= ?
        """
        if valid_only:
            query += " AND s.is_valid = TRUE"
        query += " ORDER BY s.published_at DESC LIMIT ?"

        result = self.conn.execute(query, [since, limit])
        columns = [desc[0] for desc in result.description]
        return [dict(zip(columns, row)) for row in result.fetchall()]

    # Snapshot operations
    def insert_snapshot(self, snapshot_data: dict[str, Any]) -> None:
        """Insert a market snapshot."""
        self.conn.execute(
            """
            INSERT INTO snapshots (
                snapshot_id, timestamp, sentiment_index, sentiment_change_1h,
                sentiment_change_24h, vix_level, vix_regime, fear_greed_lite,
                documents_analyzed, signals_extracted, sources_covered,
                top_themes_json, top_drivers_json, profile_sentiments_json, sentiment_divergence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                snapshot_data["snapshot_id"],
                snapshot_data["timestamp"],
                snapshot_data["sentiment_index"],
                snapshot_data.get("sentiment_change_1h", 0.0),
                snapshot_data.get("sentiment_change_24h", 0.0),
                snapshot_data.get("vix_level"),
                snapshot_data.get("vix_regime"),
                snapshot_data.get("fear_greed_lite"),
                snapshot_data.get("documents_analyzed", 0),
                snapshot_data.get("signals_extracted", 0),
                snapshot_data.get("sources_covered", 0),
                snapshot_data.get("top_themes_json"),
                snapshot_data.get("top_drivers_json"),
                snapshot_data.get("profile_sentiments_json"),
                snapshot_data.get("sentiment_divergence", 0.0),
            ],
        )

    def get_latest_snapshot(self) -> dict[str, Any] | None:
        """Get the most recent snapshot."""
        result = self.conn.execute(
            "SELECT * FROM snapshots ORDER BY timestamp DESC LIMIT 1"
        ).fetchone()
        if result is None:
            return None
        columns = [desc[0] for desc in self.conn.description]
        return dict(zip(columns, result))

    def get_snapshots_range(
        self, start: datetime, end: datetime
    ) -> list[dict[str, Any]]:
        """Get snapshots in a time range."""
        result = self.conn.execute(
            """
            SELECT * FROM snapshots 
            WHERE timestamp >= ? AND timestamp <= ?
            ORDER BY timestamp ASC
            """,
            [start, end],
        )
        columns = [desc[0] for desc in result.description]
        return [dict(zip(columns, row)) for row in result.fetchall()]

    # VIX operations
    def upsert_vix(
        self,
        date: datetime,
        open_price: float,
        high_price: float,
        low_price: float,
        close_price: float,
    ) -> None:
        """Insert or update VIX data."""
        self.conn.execute(
            """
            INSERT OR REPLACE INTO vix_history (
                date, open_price, high_price, low_price, close_price, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                date.date() if isinstance(date, datetime) else date,
                open_price,
                high_price,
                low_price,
                close_price,
                datetime.now(timezone.utc),
            ],
        )

    def get_latest_vix(self) -> dict[str, Any] | None:
        """Get most recent VIX data."""
        result = self.conn.execute(
            "SELECT * FROM vix_history ORDER BY date DESC LIMIT 1"
        ).fetchone()
        if result is None:
            return None
        columns = [desc[0] for desc in self.conn.description]
        return dict(zip(columns, result))

    def get_vix_history(self, days: int = 30) -> list[dict[str, Any]]:
        """Get VIX history for N days."""
        result = self.conn.execute(
            """
            SELECT * FROM vix_history 
            ORDER BY date DESC 
            LIMIT ?
            """,
            [days],
        )
        columns = [desc[0] for desc in result.description]
        return [dict(zip(columns, row)) for row in result.fetchall()]

    # Pipeline run operations
    def start_pipeline_run(self, run_id: str) -> None:
        """Record start of pipeline run."""
        self.conn.execute(
            """
            INSERT INTO pipeline_runs (run_id, started_at, status)
            VALUES (?, ?, 'running')
            """,
            [run_id, datetime.now(timezone.utc)],
        )

    def complete_pipeline_run(
        self,
        run_id: str,
        status: str = "completed",
        documents_processed: int = 0,
        signals_extracted: int = 0,
        errors: list[str] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> None:
        """Record completion of pipeline run."""
        import json

        self.conn.execute(
            """
            UPDATE pipeline_runs SET
                completed_at = ?,
                status = ?,
                documents_processed = ?,
                signals_extracted = ?,
                errors_json = ?,
                metrics_json = ?
            WHERE run_id = ?
            """,
            [
                datetime.now(timezone.utc),
                status,
                documents_processed,
                signals_extracted,
                json.dumps(errors) if errors else None,
                json.dumps(metrics) if metrics else None,
                run_id,
            ],
        )

    def get_pipeline_runs(self, limit: int = 24) -> list[dict[str, Any]]:
        """Get recent pipeline runs."""
        result = self.conn.execute(
            """
            SELECT * FROM pipeline_runs 
            ORDER BY started_at DESC 
            LIMIT ?
            """,
            [limit],
        )
        columns = [desc[0] for desc in result.description]
        return [dict(zip(columns, row)) for row in result.fetchall()]

    # Utility methods
    def get_dedup_hashes(self, source_id: str, since: datetime) -> set[str]:
        """Get existing dedup hashes for a source since a timestamp."""
        result = self.conn.execute(
            """
            SELECT dedup_hash FROM documents 
            WHERE source_id = ? AND published_at >= ? AND dedup_hash IS NOT NULL
            """,
            [source_id, since],
        )
        return {row[0] for row in result.fetchall()}

    def get_stats(self) -> dict[str, Any]:
        """Get database statistics."""
        stats = {}

        for table in ["documents", "signals", "drivers", "snapshots", "pipeline_runs"]:
            result = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            stats[f"{table}_count"] = result[0] if result else 0

        return stats


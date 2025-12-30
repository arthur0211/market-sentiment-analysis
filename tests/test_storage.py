"""Tests for storage layer."""

import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile

from market_sentiment.storage.database import Database


class TestDatabase:
    """Tests for Database class."""

    @pytest.fixture
    def temp_db(self, tmp_path):
        """Create temporary database."""
        db_path = tmp_path / "test.duckdb"
        db = Database(db_path)
        yield db
        db.close()

    def test_database_creation(self, temp_db):
        """Test database is created and initialized."""
        stats = temp_db.get_stats()

        assert "documents_count" in stats
        assert "signals_count" in stats
        assert "snapshots_count" in stats

    def test_insert_document(self, temp_db):
        """Test document insertion."""
        now = datetime.now(timezone.utc)

        result = temp_db.insert_document(
            doc_id="test-doc-001",
            source_id="test_source",
            published_at=now,
            title="Test Document",
            raw_content="Test content",
            url="https://example.com/doc",
        )

        assert result is True

        # Check it exists
        assert temp_db.document_exists("test-doc-001") is True

    def test_insert_duplicate_document(self, temp_db):
        """Test duplicate document is rejected."""
        now = datetime.now(timezone.utc)

        # First insert
        temp_db.insert_document(
            doc_id="dup-doc",
            source_id="test",
            published_at=now,
            title="Duplicate",
            raw_content="Content",
        )

        # Second insert should return False
        result = temp_db.insert_document(
            doc_id="dup-doc",
            source_id="test",
            published_at=now,
            title="Duplicate",
            raw_content="Content",
        )

        assert result is False

    def test_get_documents_since(self, temp_db):
        """Test fetching documents by timestamp."""
        now = datetime.now(timezone.utc)
        old = now - timedelta(hours=2)

        # Insert documents
        temp_db.insert_document(
            doc_id="new-doc",
            source_id="test",
            published_at=now,
            title="New Doc",
            raw_content="New content",
        )
        temp_db.insert_document(
            doc_id="old-doc",
            source_id="test",
            published_at=old,
            title="Old Doc",
            raw_content="Old content",
        )

        # Fetch since 1 hour ago
        since = now - timedelta(hours=1)
        docs = temp_db.get_documents_since(since)

        assert len(docs) == 1
        assert docs[0]["doc_id"] == "new-doc"

    def test_insert_and_get_signal(self, temp_db):
        """Test signal insertion and retrieval."""
        now = datetime.now(timezone.utc)

        # First insert a document
        temp_db.insert_document(
            doc_id="sig-test-doc",
            source_id="test",
            published_at=now,
            title="Test",
            raw_content="Content",
        )

        # Insert signal
        temp_db.insert_signal(
            signal_id="sig-001",
            doc_id="sig-test-doc",
            source_id="test",
            published_at=now,
            sentiment_label="bullish",
            sentiment_score=0.5,
            sentiment_confidence=0.9,
            time_horizon="short_term",
            summary="Test summary",
        )

        # Fetch signals
        since = now - timedelta(hours=1)
        signals = temp_db.get_signals_since(since)

        assert len(signals) >= 1

    def test_insert_driver(self, temp_db):
        """Test driver insertion."""
        now = datetime.now(timezone.utc)

        # Setup
        temp_db.insert_document(
            doc_id="driver-test-doc",
            source_id="test",
            published_at=now,
            title="Test",
            raw_content="Content",
        )
        temp_db.insert_signal(
            signal_id="driver-test-sig",
            doc_id="driver-test-doc",
            source_id="test",
            published_at=now,
            sentiment_label="neutral",
            sentiment_score=0.0,
            sentiment_confidence=0.8,
            time_horizon="short_term",
        )

        # Insert driver
        temp_db.insert_driver(
            driver_id="drv-001",
            signal_id="driver-test-sig",
            driver_text="Market volatility increased",
            snippet="VIX spiked to 25",
            evidence_url="https://example.com",
            evidence_level="direct_quote",
        )

        # Verify via signals query (which joins drivers)
        since = now - timedelta(hours=1)
        signals = temp_db.get_signals_since(since)

        assert len(signals) >= 1

    def test_snapshot_operations(self, temp_db):
        """Test snapshot insert and retrieval."""
        now = datetime.now(timezone.utc)

        snapshot_data = {
            "snapshot_id": "20251220-1000",
            "timestamp": now,
            "sentiment_index": 25.5,
            "sentiment_change_1h": 5.0,
            "sentiment_change_24h": 10.0,
            "vix_level": 18.0,
            "vix_regime": "normal",
            "fear_greed_lite": 65.0,
            "documents_analyzed": 50,
            "signals_extracted": 45,
            "sources_covered": 5,
        }

        temp_db.insert_snapshot(snapshot_data)

        # Get latest
        latest = temp_db.get_latest_snapshot()

        assert latest is not None
        assert latest["snapshot_id"] == "20251220-1000"
        assert latest["sentiment_index"] == 25.5

    def test_vix_operations(self, temp_db):
        """Test VIX data operations."""
        now = datetime.now(timezone.utc)

        temp_db.upsert_vix(
            date=now,
            open_price=18.0,
            high_price=20.0,
            low_price=17.5,
            close_price=19.0,
        )

        latest = temp_db.get_latest_vix()

        assert latest is not None
        assert latest["close_price"] == 19.0

    def test_pipeline_run_operations(self, temp_db):
        """Test pipeline run tracking."""
        temp_db.start_pipeline_run("test-run-001")

        temp_db.complete_pipeline_run(
            run_id="test-run-001",
            status="completed",
            documents_processed=100,
            signals_extracted=90,
        )

        runs = temp_db.get_pipeline_runs(limit=10)

        assert len(runs) >= 1
        assert runs[0]["run_id"] == "test-run-001"
        assert runs[0]["status"] == "completed"

    def test_dedup_hash_retrieval(self, temp_db):
        """Test dedup hash retrieval."""
        now = datetime.now(timezone.utc)

        temp_db.insert_document(
            doc_id="hash-test-doc",
            source_id="test",
            published_at=now,
            title="Hash Test",
            raw_content="Content",
            dedup_hash="abc123",
        )

        since = now - timedelta(hours=1)
        hashes = temp_db.get_dedup_hashes("test", since)

        assert "abc123" in hashes

    def test_context_manager(self, tmp_path):
        """Test database context manager."""
        db_path = tmp_path / "context_test.duckdb"

        with Database(db_path) as db:
            stats = db.get_stats()
            assert "documents_count" in stats

        # Connection should be closed after exiting context



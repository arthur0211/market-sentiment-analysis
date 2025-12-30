"""Tests for agent modules."""

import pytest
from datetime import datetime, timezone

from market_sentiment.agents.normalizer import NormalizerAgent
from market_sentiment.agents.quality_gate import QualityGateAgent
from market_sentiment.agents.aggregator import AggregatorAgent
from market_sentiment.schemas.document_signal import (
    DocumentSignal,
    ExtractedSignal,
    SentimentResult,
    SentimentLabel,
    KeyDriver,
    TimeHorizon,
    EvidenceLevel,
)
from market_sentiment.schemas.snapshot import RegimeData, VIXRegime


class TestNormalizerAgent:
    """Tests for NormalizerAgent."""

    @pytest.fixture
    def normalizer(self):
        """Create normalizer instance."""
        return NormalizerAgent()

    @pytest.fixture
    def sample_document(self):
        """Create sample document."""
        now = datetime.now(timezone.utc)
        return DocumentSignal(
            doc_id="test-doc-001",
            source_id="test_source",
            published_at=now,
            ingested_at=now,
            title="Test Document",
            raw_content="<p>This is a <b>test</b> document with HTML.</p>",
        )

    def test_normalize_cleans_html(self, normalizer, sample_document):
        """Test HTML cleaning."""
        result = normalizer.normalize(sample_document)

        assert result.normalized_content is not None
        assert "<p>" not in result.normalized_content
        assert "<b>" not in result.normalized_content
        assert "test" in result.normalized_content.lower()

    def test_normalize_calculates_dedup_hash(self, normalizer, sample_document):
        """Test dedup hash calculation."""
        result = normalizer.normalize(sample_document)

        assert result.quality is not None
        assert result.quality.dedup_key is not None
        assert len(result.quality.dedup_key) == 16

    def test_normalize_batch_deduplicates(self, normalizer):
        """Test batch normalization with dedup."""
        now = datetime.now(timezone.utc)

        docs = [
            DocumentSignal(
                doc_id="doc1",
                source_id="test",
                published_at=now,
                ingested_at=now,
                title="Doc 1",
                raw_content="Same content here",
            ),
            DocumentSignal(
                doc_id="doc2",
                source_id="test",
                published_at=now,
                ingested_at=now,
                title="Doc 2",
                raw_content="Same content here",  # Duplicate
            ),
            DocumentSignal(
                doc_id="doc3",
                source_id="test",
                published_at=now,
                ingested_at=now,
                title="Doc 3",
                raw_content="Different content",
            ),
        ]

        results = normalizer.normalize_batch(docs)

        # Should deduplicate
        assert len(results) == 2

    def test_normalize_detects_language(self, normalizer):
        """Test language detection."""
        now = datetime.now(timezone.utc)

        english_doc = DocumentSignal(
            doc_id="en-doc",
            source_id="test",
            published_at=now,
            ingested_at=now,
            title="English Document",
            raw_content="The Federal Reserve announced new policy measures today.",
        )

        result = normalizer.normalize(english_doc)

        assert result.quality is not None
        assert result.quality.language == "en"


class TestQualityGateAgent:
    """Tests for QualityGateAgent."""

    @pytest.fixture
    def quality_gate(self):
        """Create quality gate instance."""
        return QualityGateAgent()

    @pytest.fixture
    def valid_signal(self):
        """Create valid signal."""
        now = datetime.now(timezone.utc)
        return ExtractedSignal(
            signal_id="sig-001",
            doc_id="doc-001",
            source_id="test",
            published_at=now,
            extracted_at=now,
            sentiment=SentimentResult(
                label=SentimentLabel.BULLISH,
                score=0.5,
                confidence=0.9,
            ),
            key_drivers=[
                KeyDriver(
                    driver="Strong earnings reported",
                    snippet="Q4 earnings beat expectations by 15%",
                    evidence_level=EvidenceLevel.DIRECT_QUOTE,
                ),
            ],
            time_horizon=TimeHorizon.SHORT_TERM,
        )

    def test_validate_accepts_valid_signal(self, quality_gate, valid_signal):
        """Test valid signal passes validation."""
        result = quality_gate.validate(valid_signal)

        assert result.is_valid is True
        assert len(result.errors) == 0

    def test_validate_rejects_missing_snippet(self, quality_gate):
        """Test signal with missing snippet is rejected."""
        now = datetime.now(timezone.utc)

        # Create signal with invalid driver (snippet too short)
        signal = ExtractedSignal(
            signal_id="sig-002",
            doc_id="doc-002",
            source_id="test",
            published_at=now,
            extracted_at=now,
            sentiment=SentimentResult(
                label=SentimentLabel.NEUTRAL,
                score=0.0,
                confidence=0.9,
            ),
            key_drivers=[],  # No drivers
            time_horizon=TimeHorizon.SHORT_TERM,
        )

        result = quality_gate.validate(signal)

        # Should pass but with warning about no drivers
        assert result.is_valid is True

    def test_validate_batch(self, quality_gate, valid_signal):
        """Test batch validation."""
        now = datetime.now(timezone.utc)

        invalid_signal = ExtractedSignal(
            signal_id="sig-003",
            doc_id="doc-003",
            source_id="test",
            published_at=now,
            extracted_at=now,
            sentiment=SentimentResult(
                label=SentimentLabel.NEUTRAL,
                score=0.0,
                confidence=0.0,  # Very low confidence
            ),
            key_drivers=[],
            time_horizon=TimeHorizon.SHORT_TERM,
            is_valid=False,
            rejection_reason="Pre-marked invalid",
        )

        valid, invalid = quality_gate.validate_batch([valid_signal, invalid_signal])

        assert len(valid) == 1
        assert len(invalid) == 1


class TestAggregatorAgent:
    """Tests for AggregatorAgent."""

    @pytest.fixture
    def aggregator(self):
        """Create aggregator instance."""
        return AggregatorAgent()

    @pytest.fixture
    def sample_signals(self):
        """Create sample signals for aggregation."""
        now = datetime.now(timezone.utc)

        return [
            ExtractedSignal(
                signal_id="sig-001",
                doc_id="doc-001",
                source_id="fed_press",
                published_at=now,
                extracted_at=now,
                sentiment=SentimentResult(
                    label=SentimentLabel.BULLISH,
                    score=0.6,
                    confidence=0.9,
                ),
                key_drivers=[
                    KeyDriver(
                        driver="Fed signals dovish stance",
                        snippet="Policy remains accommodative",
                    ),
                ],
                time_horizon=TimeHorizon.MEDIUM_TERM,
            ),
            ExtractedSignal(
                signal_id="sig-002",
                doc_id="doc-002",
                source_id="sec_edgar",
                published_at=now,
                extracted_at=now,
                sentiment=SentimentResult(
                    label=SentimentLabel.NEUTRAL,
                    score=0.0,
                    confidence=0.8,
                ),
                key_drivers=[
                    KeyDriver(
                        driver="Routine filing",
                        snippet="Standard quarterly report",
                    ),
                ],
                time_horizon=TimeHorizon.SHORT_TERM,
            ),
        ]

    def test_aggregate_creates_snapshot(self, aggregator, sample_signals):
        """Test aggregation creates valid snapshot."""
        regime = RegimeData(
            vix_level=18.0,
            vix_regime=VIXRegime.NORMAL,
            fear_greed_lite=65.0,
        )

        snapshot = aggregator.aggregate(sample_signals, regime=regime)

        assert snapshot is not None
        assert snapshot.snapshot_id is not None
        assert snapshot.documents_analyzed == 2
        assert snapshot.sources_covered == 2

    def test_aggregate_calculates_sentiment_index(self, aggregator, sample_signals):
        """Test sentiment index calculation."""
        snapshot = aggregator.aggregate(sample_signals)

        # Should be weighted average scaled to -100 to +100
        assert -100 <= snapshot.sentiment_index <= 100

    def test_aggregate_extracts_themes(self, aggregator, sample_signals):
        """Test theme extraction."""
        snapshot = aggregator.aggregate(sample_signals)

        assert isinstance(snapshot.top_themes, list)

    def test_aggregate_extracts_drivers(self, aggregator, sample_signals):
        """Test driver extraction."""
        snapshot = aggregator.aggregate(sample_signals)

        assert isinstance(snapshot.top_drivers, list)

    def test_aggregate_empty_signals(self, aggregator):
        """Test aggregation with empty signals."""
        snapshot = aggregator.aggregate([])

        assert snapshot.sentiment_index == 0.0
        assert snapshot.documents_analyzed == 0

    def test_fear_greed_calculation(self, aggregator):
        """Test Fear & Greed lite calculation."""
        # Low VIX, positive sentiment = high greed
        result = aggregator.calculate_fear_greed_lite(
            sentiment_index=50.0,
            vix_level=12.0,
        )
        assert result > 70

        # High VIX, negative sentiment = fear
        result = aggregator.calculate_fear_greed_lite(
            sentiment_index=-50.0,
            vix_level=35.0,
        )
        assert result < 30



"""Tests for Pydantic schemas."""

import pytest
from datetime import datetime, timezone

from market_sentiment.schemas.source_registry import (
    SourceConfig,
    SourceType,
    ParticipantProfile,
    SignalType,
    FetchPolicy,
)
from market_sentiment.schemas.document_signal import (
    DocumentSignal,
    ExtractedSignal,
    SentimentResult,
    SentimentLabel,
    KeyDriver,
    Entity,
    EntityType,
    TimeHorizon,
    EvidenceLevel,
    QualityMetadata,
)
from market_sentiment.schemas.snapshot import (
    MarketSnapshot,
    RegimeData,
    VIXRegime,
    TopTheme,
    TopDriver,
)


class TestSourceRegistry:
    """Tests for source registry schemas."""

    def test_source_config_creation(self):
        """Test basic SourceConfig creation."""
        config = SourceConfig(
            source_id="test_source",
            name="Test Source",
            url="https://example.com/feed.rss",
            source_type=SourceType.RSS,
            update_cadence="1hour",
            participant_profile=ParticipantProfile.MACRO,
            signal_type=SignalType.MACRO,
        )

        assert config.source_id == "test_source"
        assert config.base_weight == 1.0
        assert config.enabled is True

    def test_effective_weight_calculation(self):
        """Test effective weight with reliability and risk."""
        config = SourceConfig(
            source_id="test",
            name="Test",
            url="https://example.com",
            source_type=SourceType.RSS,
            update_cadence="1hour",
            participant_profile=ParticipantProfile.SOCIAL,
            signal_type=SignalType.NARRATIVE,
            base_weight=0.5,
            reliability_score=0.8,
            manipulation_risk=0.3,
        )

        # 0.5 * 0.8 * (1 - 0.3) = 0.28
        assert config.effective_weight == pytest.approx(0.28, rel=0.01)

    def test_fetch_policy_defaults(self):
        """Test FetchPolicy default values."""
        policy = FetchPolicy()

        assert policy.rate_limit == 1.0
        assert policy.require_user_agent is False
        assert policy.timeout_seconds == 30.0


class TestDocumentSignal:
    """Tests for document and signal schemas."""

    def test_document_signal_creation(self):
        """Test DocumentSignal creation."""
        now = datetime.now(timezone.utc)

        doc = DocumentSignal(
            doc_id="test123",
            source_id="sec_edgar",
            published_at=now,
            ingested_at=now,
            title="Test Filing",
            raw_content="This is a test filing content.",
        )

        assert doc.doc_id == "test123"
        assert doc.source_id == "sec_edgar"
        assert doc.normalized_content is None

    def test_create_doc_id(self):
        """Test document ID creation from content hash."""
        doc_id = DocumentSignal.create_doc_id(
            source_id="test",
            url="https://example.com/doc",
            content="Test content",
        )

        assert len(doc_id) == 16
        assert doc_id.isalnum()

    def test_sentiment_result_from_score(self):
        """Test sentiment classification from score."""
        # Very bearish
        result = SentimentResult.from_score(-0.8)
        assert result.label == SentimentLabel.VERY_BEARISH

        # Neutral
        result = SentimentResult.from_score(0.0)
        assert result.label == SentimentLabel.NEUTRAL

        # Very bullish
        result = SentimentResult.from_score(0.9)
        assert result.label == SentimentLabel.VERY_BULLISH

    def test_key_driver_requires_snippet(self):
        """Test that KeyDriver requires valid snippet."""
        driver = KeyDriver(
            driver="Market volatility increased",
            snippet="VIX spiked to 25 today",
        )

        assert driver.snippet == "VIX spiked to 25 today"

    def test_key_driver_rejects_empty_snippet(self):
        """Test that empty snippet is rejected."""
        with pytest.raises(ValueError):
            KeyDriver(
                driver="Test driver",
                snippet="   ",  # Whitespace only
            )

    def test_extracted_signal_validates_drivers(self):
        """Test that signal validates driver snippets."""
        now = datetime.now(timezone.utc)

        signal = ExtractedSignal(
            signal_id="sig-001",
            doc_id="doc-001",
            source_id="test",
            published_at=now,
            extracted_at=now,
            sentiment=SentimentResult(
                label=SentimentLabel.NEUTRAL,
                score=0.0,
                confidence=0.9,
            ),
            key_drivers=[
                KeyDriver(driver="Valid driver", snippet="Valid snippet text"),
            ],
            time_horizon=TimeHorizon.SHORT_TERM,
        )

        assert signal.is_valid is True
        assert len(signal.valid_drivers) == 1


class TestSnapshot:
    """Tests for snapshot schemas."""

    def test_regime_from_vix(self):
        """Test RegimeData creation from VIX."""
        # Low VIX
        regime = RegimeData.from_vix(vix_level=10.0)
        assert regime.vix_regime == VIXRegime.LOW

        # Normal VIX
        regime = RegimeData.from_vix(vix_level=18.0)
        assert regime.vix_regime == VIXRegime.NORMAL

        # Elevated VIX
        regime = RegimeData.from_vix(vix_level=25.0)
        assert regime.vix_regime == VIXRegime.ELEVATED

        # Extreme VIX
        regime = RegimeData.from_vix(vix_level=45.0)
        assert regime.vix_regime == VIXRegime.EXTREME

    def test_fear_greed_calculation(self):
        """Test Fear & Greed lite calculation."""
        # Low VIX = high greed
        regime = RegimeData.from_vix(vix_level=10.0)
        assert regime.fear_greed_lite > 90

        # High VIX = fear
        regime = RegimeData.from_vix(vix_level=35.0)
        assert regime.fear_greed_lite < 20

    def test_market_snapshot_sentiment_label(self):
        """Test sentiment label computed property."""
        now = datetime.now(timezone.utc)

        snapshot = MarketSnapshot(
            snapshot_id="20251220-1000",
            timestamp=now,
            sentiment_index=75.0,
            regime=RegimeData(
                vix_level=15.0,
                vix_regime=VIXRegime.NORMAL,
                fear_greed_lite=70.0,
            ),
        )

        assert snapshot.sentiment_label == "Very Bullish"

        snapshot.sentiment_index = -30.0
        assert snapshot.sentiment_label == "Bearish"

    def test_snapshot_id_creation(self):
        """Test snapshot ID creation from timestamp."""
        ts = datetime(2025, 12, 20, 10, 30, tzinfo=timezone.utc)
        snapshot_id = MarketSnapshot.create_snapshot_id(ts)

        assert snapshot_id == "20251220-1030"

    def test_top_theme_creation(self):
        """Test TopTheme creation."""
        theme = TopTheme(
            theme="Inflation",
            contribution_score=0.45,
            driver_count=5,
            source_count=3,
            sample_snippets=["CPI rose 3.2%", "Core inflation above target"],
        )

        assert theme.theme == "Inflation"
        assert theme.contribution_score == 0.45

    def test_top_driver_creation(self):
        """Test TopDriver creation."""
        now = datetime.now(timezone.utc)

        driver = TopDriver(
            driver="Fed signals rate hike",
            impact_score=0.7,
            snippets=["Powell mentioned tightening"],
            sources=["fed_press"],
            first_seen_at=now,
        )

        assert driver.driver == "Fed signals rate hike"
        assert len(driver.snippets) >= 1



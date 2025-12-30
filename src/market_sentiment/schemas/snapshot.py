"""Market Snapshot schemas for aggregated data."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, computed_field


class VIXRegime(str, Enum):
    """VIX-based market regime classification."""

    LOW = "low"  # VIX < 12
    NORMAL = "normal"  # VIX 12-20
    ELEVATED = "elevated"  # VIX 20-30
    EXTREME = "extreme"  # VIX > 30


class RegimeData(BaseModel):
    """Market regime indicators."""

    vix_level: float = Field(description="Current VIX level")
    vix_change_1d: float = Field(
        default=0.0,
        description="VIX change from previous day",
    )
    vix_change_5d: float = Field(
        default=0.0,
        description="VIX change from 5 days ago",
    )
    vix_regime: VIXRegime = Field(description="VIX regime classification")
    fear_greed_lite: float = Field(
        default=50.0,
        description="Internal Fear & Greed indicator (0-100)",
        ge=0.0,
        le=100.0,
    )

    @classmethod
    def from_vix(
        cls,
        vix_level: float,
        vix_prev_day: float | None = None,
        vix_5d_ago: float | None = None,
        thresholds: dict[str, float] | None = None,
    ) -> "RegimeData":
        """Create RegimeData from VIX values.

        Args:
            vix_level: Current VIX level
            vix_prev_day: VIX from previous day
            vix_5d_ago: VIX from 5 days ago
            thresholds: Custom regime thresholds

        Returns:
            Configured RegimeData instance
        """
        thresholds = thresholds or {
            "low": 12.0,
            "normal": 20.0,
            "elevated": 30.0,
        }

        # Determine regime
        if vix_level < thresholds["low"]:
            regime = VIXRegime.LOW
        elif vix_level < thresholds["normal"]:
            regime = VIXRegime.NORMAL
        elif vix_level < thresholds["elevated"]:
            regime = VIXRegime.ELEVATED
        else:
            regime = VIXRegime.EXTREME

        # Calculate changes
        vix_change_1d = vix_level - vix_prev_day if vix_prev_day else 0.0
        vix_change_5d = vix_level - vix_5d_ago if vix_5d_ago else 0.0

        # Simple Fear & Greed calculation (MVP v0)
        # Maps VIX 10-40 to Fear & Greed 100-0 (inverted)
        fear_greed = max(0, min(100, 100 - (vix_level - 10) * (100 / 30)))

        return cls(
            vix_level=vix_level,
            vix_change_1d=vix_change_1d,
            vix_change_5d=vix_change_5d,
            vix_regime=regime,
            fear_greed_lite=fear_greed,
        )


class TopTheme(BaseModel):
    """Top theme with contribution metrics."""

    theme: str = Field(description="Theme name")
    contribution_score: float = Field(
        description="Contribution to sentiment index",
        ge=-1.0,
        le=1.0,
    )
    driver_count: int = Field(
        description="Number of drivers supporting this theme",
        ge=0,
    )
    source_count: int = Field(
        description="Number of sources mentioning this theme",
        ge=0,
    )
    sample_snippets: list[str] = Field(
        default_factory=list,
        description="Sample evidence snippets",
        max_length=5,
    )


class TopDriver(BaseModel):
    """Top driver with evidence from multiple sources."""

    driver: str = Field(description="Driver description")
    impact_score: float = Field(
        description="Impact on sentiment (-1.0 to 1.0)",
        ge=-1.0,
        le=1.0,
    )
    snippets: list[str] = Field(
        description="Evidence snippets from sources",
        min_length=1,
    )
    sources: list[str] = Field(
        description="Source IDs that mention this driver",
        min_length=1,
    )
    first_seen_at: datetime = Field(description="When driver was first seen")


class ProfileSentiment(BaseModel):
    """Sentiment metrics for a specific participant profile."""

    profile: str = Field(
        description="Participant profile (institutional, media, retail, social)"
    )
    sentiment_index: float = Field(
        description="Sentiment index for this profile (-100 to +100)",
        ge=-100.0,
        le=100.0,
    )
    document_count: int = Field(
        default=0,
        description="Number of documents analyzed from this profile",
        ge=0,
    )
    signal_count: int = Field(
        default=0,
        description="Number of signals from this profile",
        ge=0,
    )
    confidence: float = Field(
        default=0.5,
        description="Confidence in sentiment based on sample size (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    top_drivers: list[TopDriver] = Field(
        default_factory=list,
        description="Top drivers for this profile",
    )

    @computed_field
    @property
    def sentiment_label(self) -> str:
        """Get human-readable sentiment label for this profile."""
        if self.sentiment_index <= -60:
            return "Very Bearish"
        elif self.sentiment_index <= -20:
            return "Bearish"
        elif self.sentiment_index <= 20:
            return "Neutral"
        elif self.sentiment_index <= 60:
            return "Bullish"
        else:
            return "Very Bullish"


class SourceHealth(BaseModel):
    """Health metrics for a single source."""

    source_id: str = Field(description="Source identifier")
    source_name: str = Field(description="Human-readable name")
    last_fetch_at: datetime | None = Field(
        default=None,
        description="Last successful fetch timestamp",
    )
    fetch_success_rate: float = Field(
        default=1.0,
        description="Success rate (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    documents_last_hour: int = Field(
        default=0,
        description="Documents ingested in last hour",
        ge=0,
    )
    avg_fetch_time_ms: float = Field(
        default=0.0,
        description="Average fetch time in milliseconds",
        ge=0.0,
    )
    dedup_rate: float = Field(
        default=0.0,
        description="Deduplication rate (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    is_healthy: bool = Field(
        default=True,
        description="Whether source is healthy",
    )
    last_error: str | None = Field(
        default=None,
        description="Last error message if any",
    )


class PipelineHealth(BaseModel):
    """Overall pipeline health metrics."""

    last_run_at: datetime | None = Field(
        default=None,
        description="Last pipeline run timestamp",
    )
    last_run_duration_seconds: float | None = Field(
        default=None,
        description="Duration of last run in seconds",
    )
    runs_last_24h: int = Field(
        default=0,
        description="Number of runs in last 24 hours",
        ge=0,
    )
    success_rate_24h: float = Field(
        default=1.0,
        description="Success rate in last 24 hours",
        ge=0.0,
        le=1.0,
    )
    documents_processed_24h: int = Field(
        default=0,
        description="Documents processed in last 24 hours",
        ge=0,
    )
    evidence_rate: float = Field(
        default=1.0,
        description="Rate of drivers with valid evidence",
        ge=0.0,
        le=1.0,
    )
    source_health: list[SourceHealth] = Field(
        default_factory=list,
        description="Health metrics per source",
    )


class MarketSnapshot(BaseModel):
    """Complete market sentiment snapshot."""

    snapshot_id: str = Field(description="Unique snapshot identifier")
    timestamp: datetime = Field(description="Snapshot timestamp")
    
    # Core metrics
    sentiment_index: float = Field(
        description="Market sentiment index (-100 to +100)",
        ge=-100.0,
        le=100.0,
    )
    sentiment_change_1h: float = Field(
        default=0.0,
        description="Sentiment change from 1 hour ago",
    )
    sentiment_change_24h: float = Field(
        default=0.0,
        description="Sentiment change from 24 hours ago",
    )

    # Regime
    regime: RegimeData = Field(description="Market regime indicators")

    # Rankings
    top_themes: list[TopTheme] = Field(
        default_factory=list,
        description="Top contributing themes",
    )
    top_drivers: list[TopDriver] = Field(
        default_factory=list,
        description="Top drivers with evidence",
    )

    # Stats
    documents_analyzed: int = Field(
        default=0,
        description="Number of documents analyzed",
        ge=0,
    )
    signals_extracted: int = Field(
        default=0,
        description="Number of signals extracted",
        ge=0,
    )
    sources_covered: int = Field(
        default=0,
        description="Number of sources covered",
        ge=0,
    )

    # Health
    pipeline_health: PipelineHealth | None = Field(
        default=None,
        description="Pipeline health metrics",
    )

    # Profile-based sentiment analysis
    profile_sentiments: list[ProfileSentiment] = Field(
        default_factory=list,
        description="Sentiment breakdown by participant profile",
    )
    sentiment_divergence: float = Field(
        default=0.0,
        description="Divergence between institutional and retail sentiment (-200 to +200)",
        ge=-200.0,
        le=200.0,
    )

    @computed_field
    @property
    def sentiment_label(self) -> str:
        """Get human-readable sentiment label."""
        if self.sentiment_index <= -60:
            return "Very Bearish"
        elif self.sentiment_index <= -20:
            return "Bearish"
        elif self.sentiment_index <= 20:
            return "Neutral"
        elif self.sentiment_index <= 60:
            return "Bullish"
        else:
            return "Very Bullish"

    @classmethod
    def create_snapshot_id(cls, timestamp: datetime) -> str:
        """Create snapshot ID from timestamp.

        Args:
            timestamp: Snapshot timestamp

        Returns:
            Snapshot identifier (YYYYMMDD-HHMM format)
        """
        return timestamp.strftime("%Y%m%d-%H%M")

    def to_dict_for_storage(self) -> dict[str, Any]:
        """Convert to dictionary for database storage."""
        return {
            "snapshot_id": self.snapshot_id,
            "timestamp": self.timestamp.isoformat(),
            "sentiment_index": self.sentiment_index,
            "sentiment_change_1h": self.sentiment_change_1h,
            "sentiment_change_24h": self.sentiment_change_24h,
            "vix_level": self.regime.vix_level,
            "vix_regime": self.regime.vix_regime.value,
            "fear_greed_lite": self.regime.fear_greed_lite,
            "documents_analyzed": self.documents_analyzed,
            "signals_extracted": self.signals_extracted,
            "sources_covered": self.sources_covered,
            "top_themes_json": [t.model_dump() for t in self.top_themes],
            "top_drivers_json": [d.model_dump(mode="json") for d in self.top_drivers],
            "profile_sentiments_json": [p.model_dump(mode="json") for p in self.profile_sentiments],
            "sentiment_divergence": self.sentiment_divergence,
        }

    def get_profile_sentiment(self, profile: str) -> ProfileSentiment | None:
        """Get sentiment for a specific profile.

        Args:
            profile: Profile name (institutional, media, retail, social)

        Returns:
            ProfileSentiment or None if not found
        """
        for ps in self.profile_sentiments:
            if ps.profile == profile:
                return ps
        return None

    def get_institutional_vs_retail_divergence(self) -> tuple[float, str]:
        """Calculate divergence between institutional and retail sentiment.

        Returns:
            Tuple of (divergence_value, interpretation)
        """
        inst = self.get_profile_sentiment("institutional")
        retail = self.get_profile_sentiment("retail")

        if not inst or not retail:
            return (0.0, "Insufficient data")

        divergence = inst.sentiment_index - retail.sentiment_index

        if abs(divergence) < 20:
            interpretation = "Aligned - Both groups agree on market direction"
        elif divergence > 60:
            interpretation = "Strong divergence - Institutions bullish, Retail bearish (potential bottom)"
        elif divergence > 20:
            interpretation = "Moderate divergence - Institutions more bullish than Retail"
        elif divergence < -60:
            interpretation = "Strong divergence - Retail bullish, Institutions bearish (potential top)"
        else:
            interpretation = "Moderate divergence - Retail more bullish than Institutions"

        return (divergence, interpretation)


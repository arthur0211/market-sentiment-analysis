"""Source Registry schemas for data source configuration."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class ParticipantProfile(str, Enum):
    """Profile of the data source participant."""

    # Institutional/Regulatory sources (highest weight)
    INSTITUTIONAL = "institutional"  # SEC, Fed, BLS, BEA - official sources
    POLICY = "policy"  # Fed, regulators
    REGULATOR = "regulator"  # SEC, regulatory bodies
    MACRO = "macro"  # BLS, BEA, economic agencies
    ISSUER = "issuer"  # Companies filing with SEC
    
    # Media sources (medium weight)
    MEDIA = "media"  # Yahoo Finance, MarketWatch, CNBC, Reuters
    
    # Retail/Social sources (lower weight, but useful for sentiment divergence)
    RETAIL = "retail"  # Reddit WSB, retail investor forums
    SOCIAL = "social"  # Twitter/X, general social media
    
    # Market data (regime indicators)
    MARKET_DATA = "market_data"  # VIX, prices, volume data


class SignalType(str, Enum):
    """Type of signal from the source."""

    PRIMARY = "primary"  # Direct market-moving events
    POLICY = "policy"  # Policy decisions and communications
    MACRO = "macro"  # Macroeconomic data
    NARRATIVE = "narrative"  # Market narrative/sentiment
    REGIME = "regime"  # Volatility/risk regime indicators


class SourceType(str, Enum):
    """Type of data source."""

    RSS = "rss"
    ATOM = "atom"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    ICS = "ics"
    WEB_SCRAPE = "web_scrape"  # For sources requiring HTML parsing


class FetchPolicy(BaseModel):
    """Configuration for fetching data from a source."""

    rate_limit: float = Field(
        default=1.0,
        description="Maximum requests per second",
        ge=0.1,
        le=100.0,
    )
    require_user_agent: bool = Field(
        default=False,
        description="Whether source requires custom User-Agent",
    )
    respect_fair_access: bool = Field(
        default=True,
        description="Whether to respect fair access policies (SEC)",
    )
    headers: dict[str, str] = Field(
        default_factory=dict,
        description="Additional headers to include",
    )
    timeout_seconds: float = Field(
        default=30.0,
        description="Request timeout in seconds",
    )


class SourceConfig(BaseModel):
    """Configuration for a data source."""

    source_id: str = Field(
        description="Unique identifier for the source",
        min_length=1,
        max_length=50,
    )
    name: str = Field(
        description="Human-readable name",
        min_length=1,
    )
    url: str = Field(description="Source URL")
    source_type: SourceType = Field(description="Type of data source")
    update_cadence: str = Field(
        description="Expected update frequency (e.g., '10min', '1hour', 'daily')"
    )
    participant_profile: ParticipantProfile = Field(
        description="Profile of the source participant"
    )
    signal_type: SignalType = Field(description="Type of signal from this source")
    base_weight: float = Field(
        default=1.0,
        description="Base weight for aggregation (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    half_life_hours: float = Field(
        default=24.0,
        description="Signal half-life in hours for decay",
        gt=0.0,
    )
    reliability_score: float = Field(
        default=0.9,
        description="Source reliability (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    manipulation_risk: float = Field(
        default=0.1,
        description="Risk of manipulation (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    fetch_policy: FetchPolicy = Field(
        default_factory=FetchPolicy,
        description="Fetch configuration",
    )
    enabled: bool = Field(
        default=True,
        description="Whether source is enabled",
    )

    @property
    def effective_weight(self) -> float:
        """Calculate effective weight considering reliability and manipulation risk."""
        return self.base_weight * self.reliability_score * (1 - self.manipulation_risk)


class SourceRegistry(BaseModel):
    """Registry of all configured data sources."""

    sources: dict[str, SourceConfig] = Field(
        default_factory=dict,
        description="Map of source_id to configuration",
    )
    signal_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "primary": 1.0,
            "policy": 1.0,
            "macro": 0.9,
            "regime": 0.8,
            "narrative": 0.3,
        },
        description="Weights by signal type",
    )
    vix_regime_thresholds: dict[str, float] = Field(
        default_factory=lambda: {
            "low": 12.0,
            "normal": 20.0,
            "elevated": 30.0,
            "extreme": 40.0,
        },
        description="VIX thresholds for regime classification",
    )

    def get_enabled_sources(self) -> list[SourceConfig]:
        """Get list of enabled sources."""
        return [s for s in self.sources.values() if s.enabled]

    def get_sources_by_type(self, signal_type: SignalType) -> list[SourceConfig]:
        """Get sources by signal type."""
        return [
            s for s in self.sources.values() if s.enabled and s.signal_type == signal_type
        ]

    def get_sources_by_profile(self, profile: ParticipantProfile) -> list[SourceConfig]:
        """Get sources by participant profile."""
        return [
            s for s in self.sources.values() if s.enabled and s.participant_profile == profile
        ]

    def get_institutional_sources(self) -> list[SourceConfig]:
        """Get all institutional/regulatory sources."""
        institutional_profiles = {
            ParticipantProfile.INSTITUTIONAL,
            ParticipantProfile.POLICY,
            ParticipantProfile.REGULATOR,
            ParticipantProfile.MACRO,
            ParticipantProfile.ISSUER,
        }
        return [
            s for s in self.sources.values()
            if s.enabled and s.participant_profile in institutional_profiles
        ]

    def get_media_sources(self) -> list[SourceConfig]:
        """Get all media sources."""
        return self.get_sources_by_profile(ParticipantProfile.MEDIA)

    def get_retail_sources(self) -> list[SourceConfig]:
        """Get all retail/social sources."""
        retail_profiles = {
            ParticipantProfile.RETAIL,
            ParticipantProfile.SOCIAL,
        }
        return [
            s for s in self.sources.values()
            if s.enabled and s.participant_profile in retail_profiles
        ]

    @classmethod
    def from_yaml(cls, path: str) -> "SourceRegistry":
        """Load registry from YAML file.

        Args:
            path: Path to YAML configuration file

        Returns:
            Configured SourceRegistry instance
        """
        import yaml
        from pathlib import Path

        yaml_path = Path(path)
        if not yaml_path.exists():
            raise FileNotFoundError(f"Source registry not found: {path}")

        with open(yaml_path) as f:
            data = yaml.safe_load(f)

        sources = {}
        for source_id, config in data.get("sources", {}).items():
            config["source_id"] = source_id
            sources[source_id] = SourceConfig(**config)

        return cls(
            sources=sources,
            signal_weights=data.get("signal_weights", {}),
            vix_regime_thresholds=data.get("vix_regime_thresholds", {}),
        )


"""Aggregator Agent for computing market sentiment indices."""

from collections import defaultdict
from datetime import datetime, timezone, timedelta
from typing import Any
import math

from market_sentiment.schemas.document_signal import ExtractedSignal, KeyDriver
from market_sentiment.schemas.snapshot import (
    MarketSnapshot,
    RegimeData,
    TopTheme,
    TopDriver,
    ProfileSentiment,
)
from market_sentiment.schemas.source_registry import SourceRegistry, SignalType, ParticipantProfile
from market_sentiment.utils.logging import get_logger

# Mapping from source_id prefix to profile category
SOURCE_TO_PROFILE = {
    # Institutional
    "sec_": "institutional",
    "fed_": "institutional",
    "bls_": "institutional",
    "bea_": "institutional",
    # Media
    "news_": "media",
    "yahoo_": "media",
    "marketwatch": "media",
    "cnbc": "media",
    "reuters": "media",
    # Retail
    "reddit_": "retail",
    # Social
    "twitter_": "social",
    # Market Data (excluded from sentiment)
    "vix": "market_data",
    "cboe": "market_data",
}

logger = get_logger(__name__)


class AggregatorAgent:
    """Agent for aggregating signals into market sentiment indices."""

    def __init__(
        self,
        registry: SourceRegistry | None = None,
        max_themes: int = 10,
        max_drivers: int = 20,
    ) -> None:
        """Initialize Aggregator Agent.

        Args:
            registry: Source registry for weights
            max_themes: Maximum themes to include
            max_drivers: Maximum drivers to include
        """
        self.registry = registry
        self.max_themes = max_themes
        self.max_drivers = max_drivers

        # Default weights by signal type
        self._signal_weights = {
            SignalType.PRIMARY: 1.0,
            SignalType.POLICY: 1.0,
            SignalType.MACRO: 0.9,
            SignalType.REGIME: 0.8,
            SignalType.NARRATIVE: 0.3,
        }

        if registry:
            for st, weight in registry.signal_weights.items():
                try:
                    self._signal_weights[SignalType(st)] = weight
                except ValueError:
                    pass

        logger.info(
            "aggregator_initialized",
            max_themes=max_themes,
            max_drivers=max_drivers,
        )

    def aggregate(
        self,
        signals: list[ExtractedSignal],
        regime: RegimeData | None = None,
        previous_snapshot: MarketSnapshot | None = None,
    ) -> MarketSnapshot:
        """Aggregate signals into a market snapshot.

        Args:
            signals: Valid extracted signals
            regime: VIX regime data
            previous_snapshot: Previous snapshot for change calculation

        Returns:
            MarketSnapshot with aggregated data
        """
        timestamp = datetime.now(timezone.utc)
        snapshot_id = MarketSnapshot.create_snapshot_id(timestamp)

        # Calculate sentiment index
        sentiment_index = self._calculate_sentiment_index(signals)

        # Calculate changes from previous snapshot
        sentiment_change_1h = 0.0
        sentiment_change_24h = 0.0

        if previous_snapshot:
            sentiment_change_1h = sentiment_index - previous_snapshot.sentiment_index
            sentiment_change_24h = sentiment_change_1h  # Simplified for MVP

        # Extract top themes
        top_themes = self._extract_top_themes(signals)

        # Extract top drivers
        top_drivers = self._extract_top_drivers(signals)

        # Use provided regime or create default
        if regime is None:
            regime = RegimeData(
                vix_level=20.0,
                vix_regime="normal",
                fear_greed_lite=50.0,
            )

        # Count sources
        sources_covered = len(set(s.source_id for s in signals))

        # Aggregate by participant profile
        profile_sentiments = self._aggregate_by_profile(signals)
        
        # Calculate divergence between institutional and retail
        sentiment_divergence = self._calculate_divergence(profile_sentiments)

        snapshot = MarketSnapshot(
            snapshot_id=snapshot_id,
            timestamp=timestamp,
            sentiment_index=sentiment_index,
            sentiment_change_1h=sentiment_change_1h,
            sentiment_change_24h=sentiment_change_24h,
            regime=regime,
            top_themes=top_themes,
            top_drivers=top_drivers,
            documents_analyzed=len(signals),
            signals_extracted=len(signals),
            sources_covered=sources_covered,
            profile_sentiments=profile_sentiments,
            sentiment_divergence=sentiment_divergence,
        )

        logger.info(
            "aggregation_completed",
            snapshot_id=snapshot_id,
            sentiment_index=sentiment_index,
            themes=len(top_themes),
            drivers=len(top_drivers),
            sources=sources_covered,
            profiles=len(profile_sentiments),
            divergence=sentiment_divergence,
        )

        return snapshot

    def _calculate_sentiment_index(
        self, signals: list[ExtractedSignal]
    ) -> float:
        """Calculate weighted sentiment index.

        Args:
            signals: Signals to aggregate

        Returns:
            Sentiment index (-100 to +100)
        """
        if not signals:
            return 0.0

        weighted_sum = 0.0
        weight_total = 0.0

        for signal in signals:
            # Get source weight
            source_weight = self._get_source_weight(signal.source_id)

            # Apply time decay
            age_hours = (datetime.now(timezone.utc) - signal.published_at).total_seconds() / 3600
            half_life = self._get_half_life(signal.source_id)
            decay = math.exp(-0.693 * age_hours / half_life)  # ln(2) ≈ 0.693

            # Combine weights
            combined_weight = source_weight * decay * signal.sentiment.confidence

            weighted_sum += signal.sentiment.score * combined_weight
            weight_total += combined_weight

        if weight_total == 0:
            return 0.0

        # Calculate weighted average and scale to -100 to +100
        weighted_avg = weighted_sum / weight_total
        return round(weighted_avg * 100, 2)

    def _get_source_weight(self, source_id: str) -> float:
        """Get weight for a source.

        Args:
            source_id: Source identifier

        Returns:
            Weight (0.0-1.0)
        """
        if self.registry and source_id in self.registry.sources:
            return self.registry.sources[source_id].effective_weight
        return 0.8  # Default

    def _get_half_life(self, source_id: str) -> float:
        """Get half-life for a source in hours.

        Args:
            source_id: Source identifier

        Returns:
            Half-life in hours
        """
        if self.registry and source_id in self.registry.sources:
            return self.registry.sources[source_id].half_life_hours
        return 24.0  # Default

    def _extract_top_themes(
        self, signals: list[ExtractedSignal]
    ) -> list[TopTheme]:
        """Extract top themes from signals.

        Args:
            signals: Signals to analyze

        Returns:
            List of top themes
        """
        # Collect themes from entities and drivers
        theme_data: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "contribution": 0.0,
            "driver_count": 0,
            "source_ids": set(),
            "snippets": [],
        })

        for signal in signals:
            # Extract themes from entities
            for entity in signal.entities:
                if entity.entity_type.value in ("topic", "macro_series"):
                    theme = entity.value.lower()
                    theme_data[theme]["contribution"] += signal.sentiment.score
                    theme_data[theme]["source_ids"].add(signal.source_id)

            # Count drivers per theme (use keywords from driver text)
            for driver in signal.key_drivers:
                # Simple keyword extraction
                words = driver.driver.lower().split()
                for word in words:
                    if len(word) > 4:  # Skip short words
                        theme_data[word]["driver_count"] += 1
                        theme_data[word]["snippets"].append(driver.snippet)
                        theme_data[word]["source_ids"].add(signal.source_id)

        # Convert to TopTheme objects
        themes = []
        for theme, data in theme_data.items():
            if data["driver_count"] > 0 or data["contribution"] != 0:
                themes.append(TopTheme(
                    theme=theme.title(),
                    contribution_score=min(1.0, max(-1.0, data["contribution"])),
                    driver_count=data["driver_count"],
                    source_count=len(data["source_ids"]),
                    sample_snippets=data["snippets"][:3],
                ))

        # Sort by absolute contribution and driver count
        themes.sort(
            key=lambda t: (abs(t.contribution_score) * 0.5 + t.driver_count * 0.5),
            reverse=True,
        )

        return themes[:self.max_themes]

    def _extract_top_drivers(
        self, signals: list[ExtractedSignal]
    ) -> list[TopDriver]:
        """Extract top drivers from signals.

        Args:
            signals: Signals to analyze

        Returns:
            List of top drivers
        """
        # Collect drivers
        driver_data: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "impact": 0.0,
            "count": 0,
            "snippets": [],
            "sources": set(),
            "first_seen": None,
        })

        for signal in signals:
            for driver in signal.key_drivers:
                # Use driver text as key (simplified grouping)
                key = driver.driver[:100].lower()

                driver_data[key]["impact"] += signal.sentiment.score
                driver_data[key]["count"] += 1
                driver_data[key]["snippets"].append(driver.snippet)
                driver_data[key]["sources"].add(signal.source_id)

                if driver_data[key]["first_seen"] is None:
                    driver_data[key]["first_seen"] = signal.published_at
                else:
                    driver_data[key]["first_seen"] = min(
                        driver_data[key]["first_seen"],
                        signal.published_at,
                    )

        # Convert to TopDriver objects
        drivers = []
        for driver_text, data in driver_data.items():
            if data["count"] > 0:
                drivers.append(TopDriver(
                    driver=driver_text.capitalize(),
                    impact_score=min(1.0, max(-1.0, data["impact"] / data["count"])),
                    snippets=list(set(data["snippets"]))[:5],
                    sources=list(data["sources"]),
                    first_seen_at=data["first_seen"] or datetime.now(timezone.utc),
                ))

        # Sort by absolute impact
        drivers.sort(key=lambda d: abs(d.impact_score), reverse=True)

        return drivers[:self.max_drivers]

    def calculate_fear_greed_lite(
        self,
        sentiment_index: float,
        vix_level: float,
    ) -> float:
        """Calculate simple Fear & Greed indicator.

        Args:
            sentiment_index: Current sentiment index (-100 to +100)
            vix_level: Current VIX level

        Returns:
            Fear & Greed value (0-100, 0=extreme fear, 100=extreme greed)
        """
        # Sentiment contribution (50%)
        sentiment_component = (sentiment_index + 100) / 2  # 0-100

        # VIX contribution (50%) - inverted, lower VIX = higher greed
        # VIX 10 -> 100, VIX 40 -> 0
        vix_component = max(0, min(100, 100 - (vix_level - 10) * (100 / 30)))

        # Combine
        fear_greed = (sentiment_component * 0.5) + (vix_component * 0.5)

        return round(fear_greed, 1)

    def _get_profile_for_source(self, source_id: str) -> str:
        """Map source_id to participant profile.

        Args:
            source_id: Source identifier

        Returns:
            Profile name (institutional, media, retail, social, market_data)
        """
        source_lower = source_id.lower()
        
        for prefix, profile in SOURCE_TO_PROFILE.items():
            if source_lower.startswith(prefix):
                return profile
        
        # Check registry for profile
        if self.registry and source_id in self.registry.sources:
            source_config = self.registry.sources[source_id]
            profile_value = source_config.participant_profile.value
            
            # Map enum values to our profile categories
            if profile_value in ("institutional", "policy", "regulator", "macro", "issuer"):
                return "institutional"
            elif profile_value == "media":
                return "media"
            elif profile_value == "retail":
                return "retail"
            elif profile_value == "social":
                return "social"
            elif profile_value == "market_data":
                return "market_data"
        
        # Default to institutional (conservative)
        return "institutional"

    def _aggregate_by_profile(
        self, signals: list[ExtractedSignal]
    ) -> list[ProfileSentiment]:
        """Aggregate signals by participant profile.

        Args:
            signals: Signals to aggregate

        Returns:
            List of ProfileSentiment for each profile
        """
        # Group signals by profile
        profile_signals: dict[str, list[ExtractedSignal]] = defaultdict(list)
        
        for signal in signals:
            profile = self._get_profile_for_source(signal.source_id)
            if profile != "market_data":  # Exclude VIX from sentiment
                profile_signals[profile].append(signal)
        
        profile_sentiments: list[ProfileSentiment] = []
        
        for profile, profile_sigs in profile_signals.items():
            if not profile_sigs:
                continue
            
            # Calculate sentiment for this profile
            sentiment_index = self._calculate_sentiment_index(profile_sigs)
            
            # Extract top drivers for this profile
            top_drivers = self._extract_top_drivers(profile_sigs)[:5]  # Limit to 5
            
            # Calculate confidence based on sample size
            # More signals = higher confidence
            confidence = min(1.0, len(profile_sigs) / 20.0)  # Max confidence at 20+ signals
            
            profile_sentiments.append(ProfileSentiment(
                profile=profile,
                sentiment_index=sentiment_index,
                document_count=len(profile_sigs),
                signal_count=len(profile_sigs),
                confidence=round(confidence, 2),
                top_drivers=top_drivers,
            ))
        
        # Sort by profile order: institutional, media, retail, social
        profile_order = {"institutional": 0, "media": 1, "retail": 2, "social": 3}
        profile_sentiments.sort(key=lambda p: profile_order.get(p.profile, 99))
        
        logger.info(
            "profile_aggregation_completed",
            profiles=[
                {"profile": p.profile, "sentiment": p.sentiment_index, "signals": p.signal_count}
                for p in profile_sentiments
            ],
        )
        
        return profile_sentiments

    def _calculate_divergence(
        self, profile_sentiments: list[ProfileSentiment]
    ) -> float:
        """Calculate divergence between institutional and retail sentiment.

        Args:
            profile_sentiments: List of profile sentiments

        Returns:
            Divergence value (institutional - retail), range -200 to +200
        """
        institutional_sentiment = 0.0
        retail_sentiment = 0.0
        
        has_institutional = False
        has_retail = False
        
        for ps in profile_sentiments:
            if ps.profile == "institutional":
                institutional_sentiment = ps.sentiment_index
                has_institutional = True
            elif ps.profile == "retail":
                retail_sentiment = ps.sentiment_index
                has_retail = True
            elif ps.profile == "social" and not has_retail:
                # Use social as fallback for retail
                retail_sentiment = ps.sentiment_index
                has_retail = True
        
        if not has_institutional or not has_retail:
            return 0.0
        
        divergence = institutional_sentiment - retail_sentiment
        
        logger.info(
            "divergence_calculated",
            institutional=institutional_sentiment,
            retail=retail_sentiment,
            divergence=divergence,
        )
        
        return round(divergence, 2)

    def get_divergence_interpretation(self, divergence: float) -> str:
        """Get human-readable interpretation of divergence.

        Args:
            divergence: Divergence value

        Returns:
            Interpretation string
        """
        if abs(divergence) < 20:
            return "Aligned - Both groups agree on market direction"
        elif divergence > 60:
            return "Strong divergence - Institutions bullish, Retail bearish (potential contrarian buy signal)"
        elif divergence > 20:
            return "Moderate divergence - Institutions more bullish than Retail"
        elif divergence < -60:
            return "Strong divergence - Retail bullish, Institutions bearish (potential contrarian sell signal)"
        elif divergence < -20:
            return "Moderate divergence - Retail more bullish than Institutions"
        else:
            return "Slight divergence - Minor disagreement between groups"


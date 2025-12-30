"""Federal Reserve Agent for policy communications ingestion."""

from datetime import datetime
from typing import Any
import re

from market_sentiment.agents.sources.base import BaseSourceAgent
from market_sentiment.schemas.source_registry import (
    SourceConfig,
    SourceType,
    ParticipantProfile,
    SignalType,
    FetchPolicy,
)
from market_sentiment.schemas.document_signal import DocumentSignal
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)

# Fed RSS feeds
FED_PRESS_RELEASES_URL = "https://www.federalreserve.gov/feeds/press_all.xml"
FED_SPEECHES_URL = "https://www.federalreserve.gov/feeds/speeches.xml"
FED_TESTIMONY_URL = "https://www.federalreserve.gov/feeds/testimony.xml"

# Keywords for tone classification
HAWKISH_KEYWORDS = [
    "inflation", "inflationary", "price stability", "tightening",
    "rate hike", "raise rates", "higher rates", "restrictive",
    "overheating", "overheated", "hot", "strong labor",
    "above target", "elevated inflation", "price pressures",
    "normalize", "normalization", "reduce balance sheet",
    "quantitative tightening", "QT",
]

DOVISH_KEYWORDS = [
    "growth concerns", "slowdown", "recession", "weak",
    "rate cut", "lower rates", "accommodative", "stimulus",
    "support", "supporting", "easing", "ease",
    "below target", "subdued inflation", "soft landing",
    "patience", "patient", "wait and see", "data dependent",
    "downside risks", "uncertainty", "headwinds",
]

NEUTRAL_KEYWORDS = [
    "balanced", "gradual", "measured", "appropriate",
    "monitoring", "assessing", "reviewing", "evaluating",
]


def get_default_fed_config() -> SourceConfig:
    """Get default Fed press releases configuration."""
    return SourceConfig(
        source_id="fed_press",
        name="Federal Reserve Press Releases",
        url=FED_PRESS_RELEASES_URL,
        source_type=SourceType.RSS,
        update_cadence="1hour",
        participant_profile=ParticipantProfile.POLICY,
        signal_type=SignalType.POLICY,
        base_weight=1.0,
        half_life_hours=48,
        reliability_score=0.99,
        manipulation_risk=0.0,
        fetch_policy=FetchPolicy(rate_limit=1),
    )


def get_fed_speeches_config() -> SourceConfig:
    """Get Fed speeches configuration."""
    return SourceConfig(
        source_id="fed_speeches",
        name="Federal Reserve Speeches",
        url=FED_SPEECHES_URL,
        source_type=SourceType.RSS,
        update_cadence="1hour",
        participant_profile=ParticipantProfile.POLICY,
        signal_type=SignalType.POLICY,
        base_weight=0.9,
        half_life_hours=72,
        reliability_score=0.99,
        manipulation_risk=0.0,
        fetch_policy=FetchPolicy(rate_limit=1),
    )


class FedAgent(BaseSourceAgent):
    """Agent for ingesting Federal Reserve communications."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        include_speeches: bool = True,
        **kwargs: Any,
    ) -> None:
        """Initialize Fed Agent.

        Args:
            config: Source configuration (uses default if None)
            include_speeches: Whether to also fetch speeches
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_default_fed_config()
        super().__init__(config=config, **kwargs)
        self.include_speeches = include_speeches
        self._speeches_config = get_fed_speeches_config() if include_speeches else None

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch Fed communications.

        Args:
            since: Fetch after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        documents: list[DocumentSignal] = []

        # Fetch press releases
        press_docs = await self._fetch_feed(self.config.url, since, "press")
        documents.extend(press_docs)

        # Fetch speeches if enabled
        if self.include_speeches and self._speeches_config:
            speech_docs = await self._fetch_feed(
                self._speeches_config.url, since, "speech"
            )
            documents.extend(speech_docs)

        logger.info(
            "fed_fetch_completed",
            press_releases=len(press_docs),
            speeches=len(documents) - len(press_docs),
        )

        return documents

    async def _fetch_feed(
        self, url: str, since: datetime, doc_type: str
    ) -> list[DocumentSignal]:
        """Fetch a single RSS feed.

        Args:
            url: Feed URL
            since: Cutoff timestamp
            doc_type: Document type for logging

        Returns:
            List of documents
        """
        try:
            feed = await self.fetch_rss(url)
        except Exception as e:
            logger.error(
                "fed_feed_fetch_failed",
                url=url,
                error=str(e),
            )
            return []

        documents: list[DocumentSignal] = []

        for entry in feed.entries:
            try:
                doc = self._parse_entry(entry, since, doc_type)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.warning(
                    "fed_entry_parse_failed",
                    doc_type=doc_type,
                    error=str(e),
                )

        return documents

    def _parse_entry(
        self, entry: Any, since: datetime, doc_type: str
    ) -> DocumentSignal | None:
        """Parse a single RSS entry.

        Args:
            entry: feedparser entry
            since: Cutoff timestamp
            doc_type: Type of document

        Returns:
            DocumentSignal or None
        """
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        if published_at < since:
            return None

        title = getattr(entry, "title", f"Fed {doc_type.title()}")
        url = getattr(entry, "link", None)
        content = self._extract_content(entry)

        # Classify tone
        tone_analysis = self.analyze_tone(content)

        # Build enhanced content
        enhanced_content = self._build_enhanced_content(
            title=title,
            content=content,
            doc_type=doc_type,
            tone_analysis=tone_analysis,
        )

        return self.create_document(
            title=title,
            content=enhanced_content,
            published_at=published_at,
            url=url,
        )

    def _extract_content(self, entry: Any) -> str:
        """Extract content from entry."""
        if hasattr(entry, "summary"):
            return entry.summary
        if hasattr(entry, "content") and entry.content:
            return entry.content[0].get("value", "")
        return getattr(entry, "title", "")

    def _build_enhanced_content(
        self,
        title: str,
        content: str,
        doc_type: str,
        tone_analysis: dict[str, Any],
    ) -> str:
        """Build enhanced content with tone analysis."""
        parts = [
            f"Title: {title}",
            f"Type: Federal Reserve {doc_type.title()}",
            "",
            f"Tone Analysis:",
            f"  Overall: {tone_analysis['tone']}",
            f"  Hawkish signals: {tone_analysis['hawkish_count']}",
            f"  Dovish signals: {tone_analysis['dovish_count']}",
            "",
            "Content:",
            content,
        ]

        if tone_analysis["key_phrases"]:
            parts.insert(5, f"  Key phrases: {', '.join(tone_analysis['key_phrases'][:5])}")

        return "\n".join(parts)

    def analyze_tone(self, text: str) -> dict[str, Any]:
        """Analyze Fed communication tone.

        Args:
            text: Text to analyze

        Returns:
            Dict with tone classification and details
        """
        text_lower = text.lower()

        # Count keyword occurrences
        hawkish_count = sum(
            1 for kw in HAWKISH_KEYWORDS
            if kw.lower() in text_lower
        )
        dovish_count = sum(
            1 for kw in DOVISH_KEYWORDS
            if kw.lower() in text_lower
        )

        # Extract matching phrases
        key_phrases = []
        for kw in HAWKISH_KEYWORDS + DOVISH_KEYWORDS:
            if kw.lower() in text_lower:
                key_phrases.append(kw)

        # Determine overall tone
        if hawkish_count > dovish_count * 1.5:
            tone = "hawkish"
        elif dovish_count > hawkish_count * 1.5:
            tone = "dovish"
        else:
            tone = "neutral"

        # Calculate score (-1 to 1, negative = dovish, positive = hawkish)
        total = hawkish_count + dovish_count
        if total > 0:
            score = (hawkish_count - dovish_count) / total
        else:
            score = 0.0

        return {
            "tone": tone,
            "score": score,
            "hawkish_count": hawkish_count,
            "dovish_count": dovish_count,
            "key_phrases": key_phrases,
        }

    def extract_speakers(self, text: str) -> list[str]:
        """Extract Fed official names from text.

        Args:
            text: Text to search

        Returns:
            List of speaker names found
        """
        # Common Fed officials (can be expanded)
        officials = [
            "Powell", "Chair Powell", "Chairman Powell",
            "Yellen", "Bernanke", "Greenspan",
            "Waller", "Williams", "Barkin", "Bostic",
            "Daly", "Kashkari", "Mester", "Bullard",
            "Harker", "George", "Evans", "Brainard",
        ]

        found = []
        for official in officials:
            if official.lower() in text.lower():
                found.append(official)

        return list(set(found))



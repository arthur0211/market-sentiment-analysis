"""Bureau of Economic Analysis Agent for macro releases."""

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

# BEA RSS feeds
BEA_NEWS_RSS_URL = "https://apps.bea.gov/rss/rss.xml"

# Key BEA series
BEA_SERIES_INFO = {
    "GDP": {
        "importance": "high",
        "frequency": "quarterly",
        "keywords": ["gdp", "gross domestic product", "economic growth"],
    },
    "Personal Income": {
        "importance": "medium",
        "frequency": "monthly",
        "keywords": ["personal income", "disposable income"],
    },
    "PCE": {
        "importance": "high",
        "frequency": "monthly",
        "keywords": ["pce", "personal consumption", "consumer spending"],
    },
    "Trade Balance": {
        "importance": "medium",
        "frequency": "monthly",
        "keywords": ["trade", "exports", "imports", "trade balance", "trade deficit"],
    },
    "Corporate Profits": {
        "importance": "medium",
        "frequency": "quarterly",
        "keywords": ["corporate profits", "business profits"],
    },
}


def get_default_bea_config() -> SourceConfig:
    """Get default BEA configuration."""
    return SourceConfig(
        source_id="bea_releases",
        name="Bureau of Economic Analysis Releases",
        url=BEA_NEWS_RSS_URL,
        source_type=SourceType.RSS,
        update_cadence="1hour",
        participant_profile=ParticipantProfile.MACRO,
        signal_type=SignalType.MACRO,
        base_weight=0.9,
        half_life_hours=24,
        reliability_score=0.99,
        manipulation_risk=0.0,
        fetch_policy=FetchPolicy(rate_limit=1),
    )


class BEAAgent(BaseSourceAgent):
    """Agent for ingesting BEA economic releases."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize BEA Agent.

        Args:
            config: Source configuration (uses default if None)
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_default_bea_config()
        super().__init__(config=config, **kwargs)

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch BEA releases.

        Args:
            since: Fetch after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        feed = await self.fetch_rss()
        documents: list[DocumentSignal] = []

        for entry in feed.entries:
            try:
                doc = self._parse_entry(entry, since)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.warning(
                    "bea_entry_parse_failed",
                    entry_id=getattr(entry, "id", "unknown"),
                    error=str(e),
                )

        logger.info(
            "bea_fetch_completed",
            total_entries=len(feed.entries),
            new_documents=len(documents),
        )

        return documents

    def _parse_entry(
        self, entry: Any, since: datetime
    ) -> DocumentSignal | None:
        """Parse a single RSS entry.

        Args:
            entry: feedparser entry
            since: Cutoff timestamp

        Returns:
            DocumentSignal or None
        """
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        if published_at < since:
            return None

        title = getattr(entry, "title", "BEA Release")
        url = getattr(entry, "link", None)
        content = self._extract_content(entry)

        # Classify the release
        series_info = self.classify_release(title, content)

        # Build enhanced content
        enhanced_content = self._build_enhanced_content(
            title=title,
            content=content,
            series_info=series_info,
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
        series_info: dict[str, Any],
    ) -> str:
        """Build enhanced content with classification."""
        parts = [
            f"Title: {title}",
            f"Source: Bureau of Economic Analysis",
            "",
            f"Classification:",
            f"  Series: {series_info['series']}",
            f"  Importance: {series_info['importance']}",
            f"  Frequency: {series_info['frequency']}",
        ]

        # Extract GDP/growth numbers
        growth_numbers = self._extract_growth_numbers(content)
        if growth_numbers:
            parts.append(f"  Growth figures: {', '.join(growth_numbers[:3])}")

        parts.extend(["", "Content:", content])

        return "\n".join(parts)

    def classify_release(self, title: str, content: str) -> dict[str, Any]:
        """Classify the BEA release.

        Args:
            title: Release title
            content: Release content

        Returns:
            Classification info
        """
        combined = f"{title} {content}".lower()

        for series, info in BEA_SERIES_INFO.items():
            for keyword in info["keywords"]:
                if keyword.lower() in combined:
                    return {
                        "series": series,
                        "importance": info["importance"],
                        "frequency": info["frequency"],
                    }

        return {
            "series": "Other",
            "importance": "low",
            "frequency": "unknown",
        }

    def _extract_growth_numbers(self, text: str) -> list[str]:
        """Extract growth/GDP numbers from text.

        Args:
            text: Text to search

        Returns:
            List of growth rate strings
        """
        patterns = [
            r"(\d+\.?\d*)\s*percent",
            r"(grew|contracted|increased|decreased)\s+(?:at\s+)?(?:an?\s+)?(?:annual\s+)?(?:rate\s+of\s+)?(\d+\.?\d*)",
            r"(\d+\.?\d*)\s*%\s*(annual|quarterly)?",
        ]

        numbers = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    numbers.append(" ".join(str(m) for m in match if m))
                else:
                    numbers.append(f"{match}%")

        return numbers[:5]

    def is_gdp_release(self, title: str, content: str) -> bool:
        """Check if this is a GDP release.

        Args:
            title: Release title
            content: Release content

        Returns:
            True if GDP-related
        """
        combined = f"{title} {content}".lower()
        return any(kw in combined for kw in ["gdp", "gross domestic product"])

    def extract_quarter_info(self, title: str, content: str) -> str | None:
        """Extract quarter information from release.

        Args:
            title: Release title
            content: Release content

        Returns:
            Quarter string like "Q3 2025" or None
        """
        combined = f"{title} {content}"

        # Pattern: Q1/Q2/Q3/Q4 YYYY or First/Second/Third/Fourth Quarter YYYY
        patterns = [
            r"Q([1-4])\s+(\d{4})",
            r"(First|Second|Third|Fourth)\s+Quarter\s+(\d{4})",
        ]

        quarter_map = {
            "First": "1", "Second": "2", "Third": "3", "Fourth": "4"
        }

        for pattern in patterns:
            match = re.search(pattern, combined, re.IGNORECASE)
            if match:
                q = match.group(1)
                year = match.group(2)
                if q in quarter_map:
                    q = quarter_map[q]
                return f"Q{q} {year}"

        return None


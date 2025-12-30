"""Bureau of Labor Statistics Agent for macro releases."""

from datetime import datetime
from typing import Any
import re

import httpx
from bs4 import BeautifulSoup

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

# BLS Economic Releases page (fallback since RSS is blocked)
BLS_RELEASES_URL = "https://www.bls.gov/bls/newsrels.htm"
BLS_RSS_URL = BLS_RELEASES_URL  # Fallback

# Custom headers to avoid 403
BLS_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Key BLS series and their importance
BLS_SERIES_INFO = {
    "Employment Situation": {
        "importance": "high",
        "frequency": "monthly",
        "keywords": ["employment", "jobs", "unemployment", "payroll", "nonfarm"],
    },
    "Consumer Price Index": {
        "importance": "high",
        "frequency": "monthly",
        "keywords": ["cpi", "inflation", "consumer price", "core cpi"],
    },
    "Producer Price Index": {
        "importance": "medium",
        "frequency": "monthly",
        "keywords": ["ppi", "producer price", "wholesale"],
    },
    "Job Openings": {
        "importance": "medium",
        "frequency": "monthly",
        "keywords": ["jolts", "job openings", "hires", "quits"],
    },
    "Productivity": {
        "importance": "medium",
        "frequency": "quarterly",
        "keywords": ["productivity", "unit labor costs"],
    },
    "Import/Export Prices": {
        "importance": "low",
        "frequency": "monthly",
        "keywords": ["import price", "export price"],
    },
}


def get_default_bls_config() -> SourceConfig:
    """Get default BLS configuration."""
    return SourceConfig(
        source_id="bls_releases",
        name="Bureau of Labor Statistics Releases",
        url=BLS_RSS_URL,
        source_type=SourceType.RSS,
        update_cadence="1hour",
        participant_profile=ParticipantProfile.MACRO,
        signal_type=SignalType.MACRO,
        base_weight=1.0,
        half_life_hours=24,
        reliability_score=0.99,
        manipulation_risk=0.0,
        fetch_policy=FetchPolicy(rate_limit=1),
    )


class BLSAgent(BaseSourceAgent):
    """Agent for ingesting BLS economic releases."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize BLS Agent.

        Args:
            config: Source configuration (uses default if None)
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_default_bls_config()
        super().__init__(config=config, **kwargs)

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch BLS releases via web scraping.

        Args:
            since: Fetch after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        documents: list[DocumentSignal] = []

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(BLS_RELEASES_URL, headers=BLS_HEADERS)
                response.raise_for_status()

            soup = BeautifulSoup(response.text, "lxml")

            # Find all release links in the page
            releases = soup.select("div.Release a, table.release-table a, .sub4 a")

            for link in releases[:20]:  # Limit to most recent 20
                try:
                    title = link.get_text(strip=True)
                    href = link.get("href", "")

                    if not title or not href:
                        continue

                    # Build full URL
                    if href.startswith("/"):
                        url = f"https://www.bls.gov{href}"
                    elif not href.startswith("http"):
                        url = f"https://www.bls.gov/{href}"
                    else:
                        url = href

                    # Skip non-release links
                    if not any(kw in title.lower() for kw in
                               ["employment", "cpi", "ppi", "jobs", "price", "wage",
                                "productivity", "jolts", "report", "summary"]):
                        continue

                    series_info = self.classify_release(title, "")
                    enhanced_content = self._build_enhanced_content(
                        title=title,
                        content=f"BLS Economic Release: {title}",
                        series_info=series_info,
                    )

                    doc = self.create_document(
                        title=title,
                        content=enhanced_content,
                        published_at=datetime.now(since.tzinfo or None),
                        url=url,
                    )
                    documents.append(doc)

                except Exception as e:
                    logger.debug("bls_link_parse_failed", error=str(e))

        except httpx.HTTPStatusError as e:
            logger.error(
                "bls_fetch_failed",
                status=e.response.status_code,
                error=str(e),
            )
        except Exception as e:
            logger.error("bls_fetch_error", error=str(e))

        logger.info(
            "bls_fetch_completed",
            total_entries=len(documents),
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

        title = getattr(entry, "title", "BLS Release")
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
            f"Source: Bureau of Labor Statistics",
            "",
            f"Classification:",
            f"  Series: {series_info['series']}",
            f"  Importance: {series_info['importance']}",
            f"  Frequency: {series_info['frequency']}",
        ]

        # Extract any numbers from content
        numbers = self._extract_numbers(content)
        if numbers:
            parts.append(f"  Key figures: {', '.join(numbers[:5])}")

        parts.extend(["", "Content:", content])

        return "\n".join(parts)

    def classify_release(self, title: str, content: str) -> dict[str, Any]:
        """Classify the BLS release.

        Args:
            title: Release title
            content: Release content

        Returns:
            Classification info
        """
        combined = f"{title} {content}".lower()

        for series, info in BLS_SERIES_INFO.items():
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

    def _extract_numbers(self, text: str) -> list[str]:
        """Extract significant numbers from text.

        Args:
            text: Text to search

        Returns:
            List of number strings with context
        """
        # Pattern for percentages and changes
        patterns = [
            r"(\d+\.?\d*)\s*percent",
            r"(\d+\.?\d*)\s*%",
            r"(up|down|rose|fell|increased|decreased)\s+(\d+\.?\d*)",
            r"(\d+,?\d*,?\d*)\s+(jobs|workers|positions)",
        ]

        numbers = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    numbers.append(" ".join(str(m) for m in match if m))
                else:
                    numbers.append(str(match))

        return numbers[:10]  # Limit

    def is_high_impact_release(self, title: str, content: str) -> bool:
        """Check if this is a high-impact release.

        Args:
            title: Release title
            content: Release content

        Returns:
            True if high impact
        """
        info = self.classify_release(title, content)
        return info["importance"] == "high"


"""SEC EDGAR Agent for 8-K filings ingestion."""

from datetime import datetime, timezone
from typing import Any
import re

from market_sentiment.agents.sources.base import BaseSourceAgent
from market_sentiment.schemas.source_registry import SourceConfig, SourceType, ParticipantProfile, SignalType, FetchPolicy
from market_sentiment.schemas.document_signal import DocumentSignal
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)

# SEC EDGAR RSS feed for current filings
SEC_CURRENT_FILINGS_URL = (
    "https://www.sec.gov/cgi-bin/browse-edgar"
    "?action=getcurrent&type=8-K&company=&dateb=&owner=include&count=40&output=atom"
)

# Structured Disclosure RSS (XBRL)
SEC_XBRL_RSS_URL = "https://www.sec.gov/Archives/edgar/xbrlrss.all.xml"

# 8-K Item numbers and descriptions
ITEM_8K_DESCRIPTIONS = {
    "1.01": "Entry into Material Definitive Agreement",
    "1.02": "Termination of Material Definitive Agreement",
    "1.03": "Bankruptcy or Receivership",
    "1.04": "Mine Safety",
    "2.01": "Completion of Acquisition or Disposition",
    "2.02": "Results of Operations and Financial Condition",
    "2.03": "Creation of Direct Financial Obligation",
    "2.04": "Triggering Events",
    "2.05": "Costs of Exit or Disposal",
    "2.06": "Material Impairments",
    "3.01": "Notice of Delisting",
    "3.02": "Unregistered Sales of Equity Securities",
    "3.03": "Material Modification to Rights",
    "4.01": "Changes in Registrant's Certifying Accountant",
    "4.02": "Non-Reliance on Previously Issued Financials",
    "5.01": "Changes in Control of Registrant",
    "5.02": "Departure of Directors/Officers",
    "5.03": "Amendments to Articles of Incorporation",
    "5.04": "Temporary Suspension of Trading",
    "5.05": "Amendments to Code of Ethics",
    "5.06": "Change in Shell Company Status",
    "5.07": "Submission of Matters to Vote",
    "5.08": "Shareholder Nominations",
    "6.01": "ABS Informational and Computational Material",
    "6.02": "Change of Servicer or Trustee",
    "6.03": "Change in Credit Enhancement",
    "6.04": "Failure to Make Distribution",
    "6.05": "Securities Act Updating Disclosure",
    "7.01": "Regulation FD Disclosure",
    "8.01": "Other Events",
    "9.01": "Financial Statements and Exhibits",
}

# High materiality items (events that typically move markets)
HIGH_MATERIALITY_ITEMS = {
    "1.01", "1.02", "1.03",  # Material agreements
    "2.01", "2.02", "2.05", "2.06",  # Operations and impairments
    "4.01", "4.02",  # Accounting issues
    "5.01", "5.02",  # Control/leadership changes
}


def get_default_sec_config() -> SourceConfig:
    """Get default SEC EDGAR configuration."""
    return SourceConfig(
        source_id="sec_edgar",
        name="SEC EDGAR 8-K Filings",
        url=SEC_CURRENT_FILINGS_URL,
        source_type=SourceType.ATOM,
        update_cadence="10min",
        participant_profile=ParticipantProfile.ISSUER,
        signal_type=SignalType.PRIMARY,
        base_weight=1.0,
        half_life_hours=24,
        reliability_score=0.95,
        manipulation_risk=0.05,
        fetch_policy=FetchPolicy(
            rate_limit=10,
            require_user_agent=True,
            respect_fair_access=True,
        ),
    )


class SECAgent(BaseSourceAgent):
    """Agent for ingesting SEC EDGAR 8-K filings."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize SEC Agent.

        Args:
            config: Source configuration (uses default if None)
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_default_sec_config()
        super().__init__(config=config, **kwargs)

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch 8-K filings from SEC EDGAR.

        Args:
            since: Fetch filings after this timestamp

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
                    "entry_parse_failed",
                    source_id=self.source_id,
                    entry_id=getattr(entry, "id", "unknown"),
                    error=str(e),
                )

        logger.info(
            "sec_fetch_completed",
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
            DocumentSignal or None if should be skipped
        """
        # Parse publication date
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        # Skip if before cutoff
        if published_at < since:
            return None

        # Extract title and URL
        title = getattr(entry, "title", "Untitled 8-K Filing")
        url = getattr(entry, "link", None)

        # Get content
        content = self._extract_content(entry)

        # Extract 8-K item numbers
        items = self._extract_item_numbers(title, content)

        # Build enhanced content with item descriptions
        enhanced_content = self._build_enhanced_content(
            title=title,
            content=content,
            items=items,
            entry=entry,
        )

        return self.create_document(
            title=title,
            content=enhanced_content,
            published_at=published_at,
            url=url,
        )

    def _extract_content(self, entry: Any) -> str:
        """Extract content from entry.

        Args:
            entry: feedparser entry

        Returns:
            Extracted content text
        """
        # Try summary first
        if hasattr(entry, "summary"):
            return entry.summary

        # Try content
        if hasattr(entry, "content") and entry.content:
            return entry.content[0].get("value", "")

        # Fallback to title
        return getattr(entry, "title", "")

    def _extract_item_numbers(self, title: str, content: str) -> list[str]:
        """Extract 8-K item numbers from title/content.

        Args:
            title: Filing title
            content: Filing content

        Returns:
            List of item numbers (e.g., ["2.02", "9.01"])
        """
        combined = f"{title} {content}"

        # Pattern: Item X.XX or Items X.XX
        pattern = r"Items?\s*(\d+\.\d+)"
        matches = re.findall(pattern, combined, re.IGNORECASE)

        # Validate against known items
        valid_items = [m for m in matches if m in ITEM_8K_DESCRIPTIONS]

        return list(set(valid_items))

    def _build_enhanced_content(
        self,
        title: str,
        content: str,
        items: list[str],
        entry: Any,
    ) -> str:
        """Build enhanced content with metadata.

        Args:
            title: Filing title
            content: Raw content
            items: Extracted item numbers
            entry: Original entry

        Returns:
            Enhanced content string
        """
        parts = [f"Title: {title}", ""]

        # Add company info if available
        if hasattr(entry, "edgar_companyname"):
            parts.append(f"Company: {entry.edgar_companyname}")
        if hasattr(entry, "edgar_cik"):
            parts.append(f"CIK: {entry.edgar_cik}")

        # Add item descriptions
        if items:
            parts.append("")
            parts.append("8-K Items:")
            for item in sorted(items):
                desc = ITEM_8K_DESCRIPTIONS.get(item, "Unknown")
                materiality = "HIGH" if item in HIGH_MATERIALITY_ITEMS else "NORMAL"
                parts.append(f"  - Item {item}: {desc} [{materiality}]")

        parts.append("")
        parts.append("Content:")
        parts.append(content)

        return "\n".join(parts)

    def classify_materiality(self, items: list[str]) -> str:
        """Classify overall materiality based on items.

        Args:
            items: List of 8-K item numbers

        Returns:
            Materiality level: "high", "medium", or "low"
        """
        if not items:
            return "low"

        high_count = sum(1 for i in items if i in HIGH_MATERIALITY_ITEMS)

        if high_count >= 2:
            return "high"
        elif high_count == 1:
            return "medium"
        else:
            return "low"

    def get_item_descriptions(self, items: list[str]) -> dict[str, str]:
        """Get descriptions for item numbers.

        Args:
            items: List of item numbers

        Returns:
            Dict mapping item numbers to descriptions
        """
        return {
            item: ITEM_8K_DESCRIPTIONS.get(item, "Unknown")
            for item in items
        }



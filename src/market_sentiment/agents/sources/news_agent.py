"""News Agent for financial news RSS feeds (Media/Narrative profile)."""

from datetime import datetime
from typing import Any
import re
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

# News RSS Sources
NEWS_SOURCES = {
    "yahoo_finance": {
        "name": "Yahoo Finance",
        "url": "https://finance.yahoo.com/rss/topstories",
        "weight": 0.6,
    },
    "marketwatch_top": {
        "name": "MarketWatch Top Stories",
        "url": "https://feeds.marketwatch.com/marketwatch/topstories",
        "weight": 0.6,
    },
    "marketwatch_markets": {
        "name": "MarketWatch Markets",
        "url": "https://feeds.marketwatch.com/marketwatch/marketpulse",
        "weight": 0.6,
    },
    "cnbc_top": {
        "name": "CNBC Top News",
        "url": "https://www.cnbc.com/id/100003114/device/rss/rss.html",
        "weight": 0.5,
    },
    "cnbc_world": {
        "name": "CNBC World",
        "url": "https://www.cnbc.com/id/100727362/device/rss/rss.html",
        "weight": 0.5,
    },
    "cnbc_economy": {
        "name": "CNBC Economy",
        "url": "https://www.cnbc.com/id/20910258/device/rss/rss.html",
        "weight": 0.6,
    },
}

# Keywords to prioritize market-relevant news
MARKET_KEYWORDS = {
    "fed", "federal reserve", "interest rate", "inflation", "gdp",
    "employment", "jobs", "unemployment", "cpi", "ppi", "retail sales",
    "earnings", "revenue", "profit", "guidance", "forecast",
    "stock", "market", "dow", "nasdaq", "s&p", "treasury", "bond",
    "rally", "selloff", "crash", "bull", "bear", "volatility", "vix",
    "oil", "gold", "crypto", "bitcoin", "etf", "ipo",
    "merger", "acquisition", "buyback", "dividend",
    "china", "tariff", "trade", "sanctions", "geopolitical",
}


def get_yahoo_finance_config() -> SourceConfig:
    """Get Yahoo Finance configuration."""
    return SourceConfig(
        source_id="yahoo_finance",
        name="Yahoo Finance",
        url=NEWS_SOURCES["yahoo_finance"]["url"],
        source_type=SourceType.RSS,
        update_cadence="15min",
        participant_profile=ParticipantProfile.MEDIA,
        signal_type=SignalType.NARRATIVE,
        base_weight=0.6,
        half_life_hours=4,
        reliability_score=0.7,
        manipulation_risk=0.3,
        fetch_policy=FetchPolicy(
            rate_limit=2,
            require_user_agent=True,
        ),
        enabled=True,
    )


def get_marketwatch_config() -> SourceConfig:
    """Get MarketWatch configuration."""
    return SourceConfig(
        source_id="marketwatch",
        name="MarketWatch",
        url=NEWS_SOURCES["marketwatch_top"]["url"],
        source_type=SourceType.RSS,
        update_cadence="15min",
        participant_profile=ParticipantProfile.MEDIA,
        signal_type=SignalType.NARRATIVE,
        base_weight=0.6,
        half_life_hours=4,
        reliability_score=0.7,
        manipulation_risk=0.3,
        fetch_policy=FetchPolicy(
            rate_limit=2,
            require_user_agent=True,
        ),
        enabled=True,
    )


def get_cnbc_config() -> SourceConfig:
    """Get CNBC configuration."""
    return SourceConfig(
        source_id="cnbc",
        name="CNBC News",
        url=NEWS_SOURCES["cnbc_top"]["url"],
        source_type=SourceType.RSS,
        update_cadence="15min",
        participant_profile=ParticipantProfile.MEDIA,
        signal_type=SignalType.NARRATIVE,
        base_weight=0.5,
        half_life_hours=4,
        reliability_score=0.7,
        manipulation_risk=0.3,
        fetch_policy=FetchPolicy(
            rate_limit=2,
            require_user_agent=True,
        ),
        enabled=True,
    )


class NewsAgent(BaseSourceAgent):
    """Agent for ingesting financial news from multiple RSS sources."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        sources: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize News Agent.

        Args:
            config: Source configuration (uses Yahoo Finance default if None)
            sources: List of source IDs to fetch from NEWS_SOURCES
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_yahoo_finance_config()
        super().__init__(config=config, **kwargs)

        # If no sources specified, use all enabled sources
        self.source_ids = sources or list(NEWS_SOURCES.keys())
        self._seen_urls: set[str] = set()  # For cross-source dedup

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch news from all configured sources.

        Args:
            since: Fetch articles after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        all_documents: list[DocumentSignal] = []

        for source_id in self.source_ids:
            if source_id not in NEWS_SOURCES:
                continue

            source_info = NEWS_SOURCES[source_id]
            try:
                docs = await self._fetch_source(source_id, source_info, since)
                all_documents.extend(docs)
            except Exception as e:
                logger.warning(
                    "news_source_failed",
                    source_id=source_id,
                    error=str(e),
                )

        # Deduplicate across sources
        unique_docs = self._deduplicate(all_documents)

        logger.info(
            "news_fetch_completed",
            sources_fetched=len(self.source_ids),
            total_articles=len(all_documents),
            unique_articles=len(unique_docs),
        )

        return unique_docs

    async def _fetch_source(
        self, source_id: str, source_info: dict, since: datetime
    ) -> list[DocumentSignal]:
        """Fetch articles from a single news source.

        Args:
            source_id: Source identifier
            source_info: Source configuration dict
            since: Cutoff timestamp

        Returns:
            List of documents
        """
        url = source_info["url"]

        try:
            feed = await self.fetch_rss(url)
        except Exception as e:
            logger.error(
                "news_feed_failed",
                source_id=source_id,
                url=url,
                error=str(e),
            )
            return []

        documents: list[DocumentSignal] = []

        for entry in feed.entries:
            try:
                doc = self._parse_entry(entry, since, source_id, source_info)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.warning(
                    "news_entry_parse_failed",
                    source_id=source_id,
                    error=str(e),
                )

        return documents

    def _parse_entry(
        self, entry: Any, since: datetime, source_id: str, source_info: dict
    ) -> DocumentSignal | None:
        """Parse a single RSS entry.

        Args:
            entry: feedparser entry
            since: Cutoff timestamp
            source_id: Source identifier
            source_info: Source info dict

        Returns:
            DocumentSignal or None
        """
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        if published_at < since:
            return None

        # URL dedup
        url = getattr(entry, "link", None)
        if url and url in self._seen_urls:
            return None
        if url:
            self._seen_urls.add(url)

        title = getattr(entry, "title", "News Article")
        content = self._extract_content(entry)

        # Calculate relevance score
        relevance = self._calculate_relevance(title, content)

        # Build enhanced content
        enhanced_content = self._build_enhanced_content(
            title=title,
            content=content,
            source_id=source_id,
            source_name=source_info["name"],
            relevance=relevance,
            entry=entry,
        )

        # Use a modified source_id that includes "news_" prefix
        doc = DocumentSignal(
            doc_id=DocumentSignal.create_doc_id(f"news_{source_id}", url, content),
            source_id=f"news_{source_id}",
            published_at=published_at,
            ingested_at=datetime.now(self.parse_rss_date(None).tzinfo),
            url=url,
            title=title,
            raw_content=enhanced_content,
        )

        return doc

    def _extract_content(self, entry: Any) -> str:
        """Extract and clean content from entry."""
        content = ""

        if hasattr(entry, "summary"):
            content = entry.summary
        elif hasattr(entry, "content") and entry.content:
            content = entry.content[0].get("value", "")
        elif hasattr(entry, "description"):
            content = entry.description

        # Clean HTML
        if content:
            soup = BeautifulSoup(content, "html.parser")
            content = soup.get_text(separator=" ", strip=True)

        return content[:3000]  # Limit content length

    def _calculate_relevance(self, title: str, content: str) -> float:
        """Calculate market relevance score.

        Args:
            title: Article title
            content: Article content

        Returns:
            Relevance score 0.0-1.0
        """
        text = f"{title} {content}".lower()
        
        keyword_count = sum(1 for kw in MARKET_KEYWORDS if kw in text)
        
        # Normalize: max score at 5+ keywords
        relevance = min(1.0, keyword_count / 5.0)
        
        return round(relevance, 2)

    def _build_enhanced_content(
        self,
        title: str,
        content: str,
        source_id: str,
        source_name: str,
        relevance: float,
        entry: Any,
    ) -> str:
        """Build enhanced content with metadata."""
        parts = [
            f"Title: {title}",
            f"Source: {source_name}",
            f"Type: Financial News (Media Profile)",
            f"Market Relevance Score: {relevance:.2f}",
        ]

        # Get author if available
        author = getattr(entry, "author", None)
        if author:
            parts.append(f"Author: {author}")

        # Get categories/tags
        tags = getattr(entry, "tags", [])
        if tags:
            tag_names = [t.get("term", "") for t in tags[:5]]
            parts.append(f"Tags: {', '.join(filter(None, tag_names))}")

        parts.extend(["", "Content:", content])

        return "\n".join(parts)

    def _deduplicate(self, documents: list[DocumentSignal]) -> list[DocumentSignal]:
        """Remove duplicate documents based on title similarity.

        Args:
            documents: List of documents

        Returns:
            Deduplicated list
        """
        seen_titles: set[str] = set()
        unique: list[DocumentSignal] = []

        for doc in documents:
            # Normalize title for comparison
            normalized_title = re.sub(r"[^\w\s]", "", doc.title.lower())
            normalized_title = " ".join(normalized_title.split()[:8])  # First 8 words

            if normalized_title not in seen_titles:
                seen_titles.add(normalized_title)
                unique.append(doc)

        return unique

    def clear_seen_cache(self) -> None:
        """Clear the seen URLs cache."""
        self._seen_urls.clear()



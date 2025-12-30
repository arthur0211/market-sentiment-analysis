"""Reddit Agent for social sentiment (optional, lower weight)."""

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

# Reddit RSS URLs
REDDIT_WSB_URL = "https://www.reddit.com/r/wallstreetbets/new.rss"
REDDIT_STOCKS_URL = "https://www.reddit.com/r/stocks/new.rss"
REDDIT_INVESTING_URL = "https://www.reddit.com/r/investing/new.rss"

# Ticker pattern
TICKER_PATTERN = re.compile(r"\$([A-Z]{1,5})\b|\b([A-Z]{2,5})\b(?=\s|$|[.,!?])")

# Common words to exclude from ticker detection
NON_TICKERS = {
    "I", "A", "THE", "AND", "OR", "FOR", "TO", "IN", "ON", "AT", "BY",
    "IS", "IT", "BE", "AS", "WAS", "ARE", "AN", "SO", "IF", "MY", "UP",
    "DO", "GO", "NO", "US", "WE", "AM", "ALL", "ANY", "CAN", "HAD",
    "HAS", "HIM", "HIS", "HOW", "ITS", "MAY", "NEW", "NOW", "OLD", "OUR",
    "OUT", "OWN", "SAY", "SHE", "TOO", "TWO", "WAY", "WHO", "BOY", "DID",
    "GET", "HER", "LET", "PUT", "TOP", "USE", "SEC", "CEO", "CFO", "IPO",
    "ETF", "USD", "EUR", "GDP", "CPI", "PPI", "FED", "IMF", "ATH", "YOY",
    "QOQ", "MOM", "PE", "EPS", "ROI", "ROE", "RSI", "MACD", "EMA", "SMA",
    "TA", "DD", "YOLO", "HODL", "FUD", "FOMO", "WSB", "TL", "DR", "TLDR",
    "OP", "IMO", "IMHO", "IIRC", "AMA", "ELI", "TIL", "AFAIK", "LOL", "RIP",
}


def get_wsb_config() -> SourceConfig:
    """Get WallStreetBets configuration."""
    return SourceConfig(
        source_id="reddit_wsb",
        name="Reddit WallStreetBets",
        url=REDDIT_WSB_URL,
        source_type=SourceType.RSS,
        update_cadence="15min",
        participant_profile=ParticipantProfile.RETAIL,  # Changed to RETAIL
        signal_type=SignalType.NARRATIVE,
        base_weight=0.4,  # Increased weight for retail sentiment
        half_life_hours=3,
        reliability_score=0.4,
        manipulation_risk=0.7,
        fetch_policy=FetchPolicy(
            rate_limit=1,
            require_user_agent=True,
        ),
        enabled=True,  # ENABLED for sentiment analysis
    )


def get_stocks_config() -> SourceConfig:
    """Get r/stocks configuration."""
    return SourceConfig(
        source_id="reddit_stocks",
        name="Reddit Stocks",
        url=REDDIT_STOCKS_URL,
        source_type=SourceType.RSS,
        update_cadence="15min",
        participant_profile=ParticipantProfile.RETAIL,  # Changed to RETAIL
        signal_type=SignalType.NARRATIVE,
        base_weight=0.35,
        half_life_hours=3,
        reliability_score=0.5,
        manipulation_risk=0.5,
        fetch_policy=FetchPolicy(
            rate_limit=1,
            require_user_agent=True,
        ),
        enabled=True,  # ENABLED for sentiment analysis
    )


class RedditAgent(BaseSourceAgent):
    """Agent for ingesting Reddit social sentiment."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        subreddits: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize Reddit Agent.

        Args:
            config: Source configuration (uses WSB default if None)
            subreddits: List of subreddits to monitor
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_wsb_config()
        super().__init__(config=config, **kwargs)

        self.subreddits = subreddits or ["wallstreetbets", "stocks"]
        self._seen_ids: set[str] = set()  # For dedup

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch Reddit posts.

        Args:
            since: Fetch posts after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        all_documents: list[DocumentSignal] = []

        for subreddit in self.subreddits:
            try:
                docs = await self._fetch_subreddit(subreddit, since)
                all_documents.extend(docs)
            except Exception as e:
                logger.warning(
                    "reddit_subreddit_failed",
                    subreddit=subreddit,
                    error=str(e),
                )

        # Dedup
        unique_docs = self._deduplicate(all_documents)

        logger.info(
            "reddit_fetch_completed",
            subreddits=len(self.subreddits),
            total_posts=len(all_documents),
            unique_posts=len(unique_docs),
        )

        return unique_docs

    async def _fetch_subreddit(
        self, subreddit: str, since: datetime
    ) -> list[DocumentSignal]:
        """Fetch posts from a single subreddit.

        Args:
            subreddit: Subreddit name
            since: Cutoff timestamp

        Returns:
            List of documents
        """
        url = f"https://www.reddit.com/r/{subreddit}/new.rss"

        try:
            feed = await self.fetch_rss(url)
        except Exception as e:
            logger.error(
                "reddit_feed_failed",
                subreddit=subreddit,
                error=str(e),
            )
            return []

        documents: list[DocumentSignal] = []

        for entry in feed.entries:
            try:
                doc = self._parse_entry(entry, since, subreddit)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.warning(
                    "reddit_entry_parse_failed",
                    subreddit=subreddit,
                    error=str(e),
                )

        return documents

    def _parse_entry(
        self, entry: Any, since: datetime, subreddit: str
    ) -> DocumentSignal | None:
        """Parse a single RSS entry.

        Args:
            entry: feedparser entry
            since: Cutoff timestamp
            subreddit: Source subreddit

        Returns:
            DocumentSignal or None
        """
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        if published_at < since:
            return None

        # Skip if already seen
        post_id = getattr(entry, "id", None)
        if post_id and post_id in self._seen_ids:
            return None
        if post_id:
            self._seen_ids.add(post_id)

        title = getattr(entry, "title", "Reddit Post")
        url = getattr(entry, "link", None)
        content = self._extract_content(entry)

        # Extract tickers
        tickers = self.extract_tickers(f"{title} {content}")

        # Build enhanced content
        enhanced_content = self._build_enhanced_content(
            title=title,
            content=content,
            subreddit=subreddit,
            tickers=tickers,
            entry=entry,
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
        return ""

    def _build_enhanced_content(
        self,
        title: str,
        content: str,
        subreddit: str,
        tickers: list[str],
        entry: Any,
    ) -> str:
        """Build enhanced content with metadata."""
        parts = [
            f"Title: {title}",
            f"Source: Reddit r/{subreddit}",
            f"Type: Social/Retail Sentiment",
        ]

        if tickers:
            parts.append(f"Tickers Mentioned: {', '.join(tickers)}")

        # Get score/upvotes if available
        score = getattr(entry, "score", None)
        if score:
            parts.append(f"Score: {score}")

        parts.extend(["", "Content:", content[:2000]])  # Limit content length

        return "\n".join(parts)

    def extract_tickers(self, text: str) -> list[str]:
        """Extract stock tickers from text.

        Args:
            text: Text to search

        Returns:
            List of potential tickers
        """
        # Find $TICKER patterns
        dollar_tickers = re.findall(r"\$([A-Z]{1,5})\b", text)

        # Find capitalized words that look like tickers
        cap_words = re.findall(r"\b([A-Z]{2,5})\b", text)

        # Combine and filter
        all_tickers = set(dollar_tickers)

        for word in cap_words:
            if word not in NON_TICKERS and len(word) >= 2:
                all_tickers.add(word)

        return sorted(all_tickers)[:10]  # Limit

    def _deduplicate(self, documents: list[DocumentSignal]) -> list[DocumentSignal]:
        """Remove duplicate documents.

        Args:
            documents: List of documents

        Returns:
            Deduplicated list
        """
        seen: set[str] = set()
        unique: list[DocumentSignal] = []

        for doc in documents:
            if doc.doc_id not in seen:
                seen.add(doc.doc_id)
                unique.append(doc)

        return unique

    def clear_seen_cache(self) -> None:
        """Clear the seen IDs cache."""
        self._seen_ids.clear()


"""Twitter/X Agent using Nitter RSS for social sentiment (Social profile)."""

from datetime import datetime
from typing import Any
import re
import asyncio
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

# Nitter instances (public RSS proxies for Twitter)
# These may change or go offline - fallback is important
NITTER_INSTANCES = [
    "nitter.privacydev.net",
    "nitter.poast.org",
    "nitter.1d4.us",
    "nitter.kavin.rocks",
]

# Finance/Market Twitter accounts to follow
FINANCE_ACCOUNTS = {
    "zaborhedge": {
        "name": "Zerohedge",
        "type": "news",
        "weight": 0.4,
    },
    "DeItaone": {
        "name": "Walter Bloomberg",
        "type": "breaking_news",
        "weight": 0.5,
    },
    "unusual_whales": {
        "name": "Unusual Whales",
        "type": "options_flow",
        "weight": 0.4,
    },
    "Fxhedgers": {
        "name": "FXHedge",
        "type": "macro",
        "weight": 0.4,
    },
    "StockMKTNewz": {
        "name": "Stock Market News",
        "type": "news",
        "weight": 0.3,
    },
    "jimcramer": {
        "name": "Jim Cramer",
        "type": "analyst",
        "weight": 0.2,  # Contrarian indicator
    },
    "MarketWatch": {
        "name": "MarketWatch Official",
        "type": "media",
        "weight": 0.4,
    },
    "business": {
        "name": "Bloomberg Business",
        "type": "media",
        "weight": 0.5,
    },
}

# Ticker pattern for Twitter
TICKER_PATTERN = re.compile(r"\$([A-Z]{1,5})\b")


def get_twitter_config() -> SourceConfig:
    """Get Twitter/Nitter default configuration."""
    return SourceConfig(
        source_id="twitter_finance",
        name="Twitter Finance (via Nitter)",
        url="",  # Dynamic based on accounts
        source_type=SourceType.RSS,
        update_cadence="10min",
        participant_profile=ParticipantProfile.SOCIAL,
        signal_type=SignalType.NARRATIVE,
        base_weight=0.3,
        half_life_hours=2,  # Very short - tweets age fast
        reliability_score=0.5,
        manipulation_risk=0.6,
        fetch_policy=FetchPolicy(
            rate_limit=1,  # Be gentle with Nitter instances
            require_user_agent=True,
        ),
        enabled=True,
    )


class TwitterAgent(BaseSourceAgent):
    """Agent for ingesting Twitter/X content via Nitter RSS."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        accounts: list[str] | None = None,
        nitter_instances: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize Twitter Agent.

        Args:
            config: Source configuration
            accounts: List of Twitter usernames to follow
            nitter_instances: List of Nitter instances to try
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_twitter_config()
        super().__init__(config=config, **kwargs)

        self.accounts = accounts or list(FINANCE_ACCOUNTS.keys())
        self.nitter_instances = nitter_instances or NITTER_INSTANCES
        self._current_instance_idx = 0
        self._seen_tweet_ids: set[str] = set()

    @property
    def current_nitter_instance(self) -> str:
        """Get current Nitter instance."""
        return self.nitter_instances[self._current_instance_idx]

    def _rotate_instance(self) -> None:
        """Rotate to next Nitter instance."""
        self._current_instance_idx = (
            self._current_instance_idx + 1
        ) % len(self.nitter_instances)
        logger.info(
            "nitter_instance_rotated",
            new_instance=self.current_nitter_instance,
        )

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch tweets from all configured accounts.

        Args:
            since: Fetch tweets after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        all_documents: list[DocumentSignal] = []
        failed_accounts: list[str] = []

        for username in self.accounts:
            try:
                docs = await self._fetch_account_with_fallback(username, since)
                all_documents.extend(docs)
                # Small delay between accounts to be nice to Nitter
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.warning(
                    "twitter_account_failed",
                    username=username,
                    error=str(e),
                )
                failed_accounts.append(username)

        # Deduplicate
        unique_docs = self._deduplicate(all_documents)

        logger.info(
            "twitter_fetch_completed",
            accounts_fetched=len(self.accounts) - len(failed_accounts),
            accounts_failed=len(failed_accounts),
            total_tweets=len(all_documents),
            unique_tweets=len(unique_docs),
        )

        return unique_docs

    async def _fetch_account_with_fallback(
        self, username: str, since: datetime
    ) -> list[DocumentSignal]:
        """Fetch tweets from an account with Nitter instance fallback.

        Args:
            username: Twitter username
            since: Cutoff timestamp

        Returns:
            List of documents
        """
        # Try current instance first, then rotate on failure
        attempts = len(self.nitter_instances)

        for _ in range(attempts):
            try:
                return await self._fetch_account(username, since)
            except Exception as e:
                logger.warning(
                    "nitter_fetch_failed",
                    instance=self.current_nitter_instance,
                    username=username,
                    error=str(e),
                )
                self._rotate_instance()
                await asyncio.sleep(1)  # Wait before retry

        # All instances failed
        logger.error(
            "nitter_all_instances_failed",
            username=username,
        )
        return []

    async def _fetch_account(
        self, username: str, since: datetime
    ) -> list[DocumentSignal]:
        """Fetch tweets from a single account.

        Args:
            username: Twitter username
            since: Cutoff timestamp

        Returns:
            List of documents
        """
        url = f"https://{self.current_nitter_instance}/{username}/rss"

        try:
            feed = await self.fetch_rss(url)
        except Exception as e:
            raise RuntimeError(f"Failed to fetch {username} from {self.current_nitter_instance}: {e}")

        documents: list[DocumentSignal] = []
        account_info = FINANCE_ACCOUNTS.get(username, {"name": username, "type": "unknown", "weight": 0.3})

        for entry in feed.entries:
            try:
                doc = self._parse_entry(entry, since, username, account_info)
                if doc:
                    documents.append(doc)
            except Exception as e:
                logger.warning(
                    "twitter_entry_parse_failed",
                    username=username,
                    error=str(e),
                )

        return documents

    def _parse_entry(
        self, entry: Any, since: datetime, username: str, account_info: dict
    ) -> DocumentSignal | None:
        """Parse a single RSS entry (tweet).

        Args:
            entry: feedparser entry
            since: Cutoff timestamp
            username: Twitter username
            account_info: Account metadata

        Returns:
            DocumentSignal or None
        """
        published_at = self.parse_rss_date(
            getattr(entry, "published_parsed", None)
            or getattr(entry, "updated_parsed", None)
        )

        if published_at < since:
            return None

        # Tweet ID dedup (extract from link)
        link = getattr(entry, "link", "")
        tweet_id = link.split("/")[-1].split("#")[0] if link else None

        if tweet_id and tweet_id in self._seen_tweet_ids:
            return None
        if tweet_id:
            self._seen_tweet_ids.add(tweet_id)

        # Extract tweet text
        title = getattr(entry, "title", "")
        content = self._extract_content(entry)

        # Prefer content over title if available
        tweet_text = content if content else title

        # Extract tickers
        tickers = self._extract_tickers(tweet_text)

        # Build enhanced content
        enhanced_content = self._build_enhanced_content(
            tweet_text=tweet_text,
            username=username,
            account_info=account_info,
            tickers=tickers,
            link=link,
        )

        return DocumentSignal(
            doc_id=DocumentSignal.create_doc_id(f"twitter_{username}", link, tweet_text),
            source_id=f"twitter_{username}",
            published_at=published_at,
            ingested_at=datetime.now(self.parse_rss_date(None).tzinfo),
            url=link,
            title=f"@{username}: {tweet_text[:100]}...",
            raw_content=enhanced_content,
        )

    def _extract_content(self, entry: Any) -> str:
        """Extract and clean tweet content from entry."""
        content = ""

        if hasattr(entry, "summary"):
            content = entry.summary
        elif hasattr(entry, "description"):
            content = entry.description

        # Clean HTML (Nitter may include HTML formatting)
        if content:
            soup = BeautifulSoup(content, "html.parser")
            content = soup.get_text(separator=" ", strip=True)

        # Remove RT prefix if present
        content = re.sub(r"^RT @\w+:\s*", "", content)

        return content[:1000]  # Tweets are short

    def _extract_tickers(self, text: str) -> list[str]:
        """Extract stock tickers from tweet.

        Args:
            text: Tweet text

        Returns:
            List of tickers (with $ prefix)
        """
        matches = TICKER_PATTERN.findall(text)
        return list(set(matches))[:10]

    def _build_enhanced_content(
        self,
        tweet_text: str,
        username: str,
        account_info: dict,
        tickers: list[str],
        link: str,
    ) -> str:
        """Build enhanced content with metadata."""
        parts = [
            f"Tweet from @{username}",
            f"Account: {account_info.get('name', username)}",
            f"Account Type: {account_info.get('type', 'unknown')}",
            f"Source: Twitter/X (Social Profile)",
            f"Weight: {account_info.get('weight', 0.3):.2f}",
        ]

        if tickers:
            parts.append(f"Tickers: ${', $'.join(tickers)}")

        if link:
            parts.append(f"Link: {link}")

        parts.extend(["", "Tweet:", tweet_text])

        return "\n".join(parts)

    def _deduplicate(self, documents: list[DocumentSignal]) -> list[DocumentSignal]:
        """Remove duplicate tweets.

        Args:
            documents: List of documents

        Returns:
            Deduplicated list
        """
        seen: set[str] = set()
        unique: list[DocumentSignal] = []

        for doc in documents:
            # Use first 100 chars of content as dedup key
            content_key = doc.raw_content[:100].lower()
            content_key = re.sub(r"[^\w\s]", "", content_key)

            if content_key not in seen:
                seen.add(content_key)
                unique.append(doc)

        return unique

    def clear_seen_cache(self) -> None:
        """Clear the seen tweet IDs cache."""
        self._seen_tweet_ids.clear()

    def add_account(self, username: str, name: str = "", account_type: str = "custom", weight: float = 0.3) -> None:
        """Add a new account to monitor.

        Args:
            username: Twitter username
            name: Display name
            account_type: Account category
            weight: Sentiment weight
        """
        if username not in self.accounts:
            self.accounts.append(username)
            FINANCE_ACCOUNTS[username] = {
                "name": name or username,
                "type": account_type,
                "weight": weight,
            }
            logger.info(
                "twitter_account_added",
                username=username,
            )



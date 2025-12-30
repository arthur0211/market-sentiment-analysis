"""Base class for source agents."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any
import time

import httpx
import feedparser

from market_sentiment.schemas.source_registry import SourceConfig
from market_sentiment.schemas.document_signal import DocumentSignal
from market_sentiment.utils.logging import get_logger
from market_sentiment.utils.metrics import MetricsCollector

logger = get_logger(__name__)


class BaseSourceAgent(ABC):
    """Base class for all source agents."""

    def __init__(
        self,
        config: SourceConfig,
        metrics: MetricsCollector | None = None,
    ) -> None:
        """Initialize source agent.

        Args:
            config: Source configuration
            metrics: Optional metrics collector
        """
        self.config = config
        self.metrics = metrics
        self._client: httpx.AsyncClient | None = None

        logger.info(
            "source_agent_initialized",
            source_id=config.source_id,
            source_type=config.source_type.value,
        )

    @property
    def source_id(self) -> str:
        """Get source identifier."""
        return self.config.source_id

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            headers = self.config.fetch_policy.headers.copy()
            if self.config.fetch_policy.require_user_agent:
                from market_sentiment.config.settings import get_settings
                settings = get_settings()
                headers["User-Agent"] = settings.sec_user_agent

            self._client = httpx.AsyncClient(
                headers=headers,
                timeout=self.config.fetch_policy.timeout_seconds,
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def fetch(self, since: datetime) -> list[DocumentSignal]:
        """Fetch documents from source.

        Args:
            since: Fetch documents published after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        start_time = time.time()
        documents: list[DocumentSignal] = []
        error: str | None = None

        try:
            documents = await self._fetch_impl(since)
            logger.info(
                "fetch_completed",
                source_id=self.source_id,
                documents=len(documents),
            )
        except Exception as e:
            error = str(e)
            logger.error(
                "fetch_failed",
                source_id=self.source_id,
                error=error,
            )

        duration_ms = (time.time() - start_time) * 1000

        if self.metrics:
            self.metrics.record_fetch(
                source_id=self.source_id,
                success=error is None,
                duration_ms=duration_ms,
                documents=len(documents),
                error=error,
            )

        return documents

    @abstractmethod
    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Implementation of fetch logic.

        Args:
            since: Fetch documents published after this timestamp

        Returns:
            List of DocumentSignal objects
        """
        pass

    async def fetch_rss(self, url: str | None = None) -> feedparser.FeedParserDict:
        """Fetch and parse RSS feed.

        Args:
            url: Override URL (uses config URL if None)

        Returns:
            Parsed feed
        """
        target_url = url or self.config.url
        response = await self.client.get(target_url)
        response.raise_for_status()

        feed = feedparser.parse(response.text)

        if feed.bozo and feed.bozo_exception:
            logger.warning(
                "rss_parse_warning",
                source_id=self.source_id,
                error=str(feed.bozo_exception),
            )

        return feed

    def parse_rss_date(self, date_struct: Any) -> datetime:
        """Parse RSS date to datetime.

        Args:
            date_struct: feedparser date struct or string

        Returns:
            Timezone-aware datetime
        """
        from email.utils import parsedate_to_datetime

        if date_struct is None:
            return datetime.now(timezone.utc)

        if hasattr(date_struct, "tm_year"):
            # time.struct_time
            import calendar
            timestamp = calendar.timegm(date_struct)
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)

        if isinstance(date_struct, str):
            try:
                return parsedate_to_datetime(date_struct)
            except Exception:
                pass

        return datetime.now(timezone.utc)

    def create_document(
        self,
        title: str,
        content: str,
        published_at: datetime,
        url: str | None = None,
    ) -> DocumentSignal:
        """Create a DocumentSignal from raw data.

        Args:
            title: Document title
            content: Raw content
            published_at: Publication timestamp
            url: Source URL

        Returns:
            DocumentSignal instance
        """
        doc_id = DocumentSignal.create_doc_id(self.source_id, url, content)

        return DocumentSignal(
            doc_id=doc_id,
            source_id=self.source_id,
            published_at=published_at,
            ingested_at=datetime.now(timezone.utc),
            url=url,
            title=title,
            raw_content=content,
        )



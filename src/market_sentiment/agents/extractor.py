"""Extractor Agent for LLM-based structured extraction."""

from datetime import datetime, timezone
from typing import Any
import json

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from market_sentiment.config.settings import get_settings
from market_sentiment.schemas.document_signal import (
    DocumentSignal,
    ExtractedSignal,
    SentimentResult,
    SentimentLabel,
    KeyDriver,
    Entity,
    EntityType,
    TimeHorizon,
    EvidenceLevel,
)
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


# Pydantic model for structured LLM output
class ExtractionOutput(BaseModel):
    """Structured output from LLM extraction."""

    sentiment_score: float = Field(
        description="Sentiment score from -1.0 (very bearish) to 1.0 (very bullish)",
        ge=-1.0,
        le=1.0,
    )
    sentiment_confidence: float = Field(
        description="Confidence in sentiment assessment (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )
    time_horizon: str = Field(
        description="Time horizon: immediate, short_term, medium_term, or long_term"
    )
    summary: str = Field(
        description="Brief 1-2 sentence summary of the key message",
        max_length=500,
    )
    key_drivers: list[dict[str, str]] = Field(
        description="List of key drivers, each with 'driver' (description) and 'snippet' (exact quote from source)",
        default_factory=list,
    )
    entities: list[dict[str, str]] = Field(
        description="List of entities with 'type' (ticker/company/person/topic/macro_series) and 'value'",
        default_factory=list,
    )


EXTRACTION_SYSTEM_PROMPT = """You are a financial analyst extracting structured information from market-related documents.

Your task is to analyze the provided document and extract:
1. Sentiment: Rate from -1.0 (very bearish) to 1.0 (very bullish)
2. Time horizon: How long the signal is expected to be relevant
3. Key drivers: The main factors/events driving the sentiment
4. Entities: Companies, tickers, people, or topics mentioned

CRITICAL RULES:
- Every key driver MUST include an exact snippet (quote) from the source document
- Never fabricate or assume information not present in the document
- Be conservative with sentiment scores - use extreme values only for clear signals
- Focus on market-relevant information

Time horizon options:
- immediate: < 1 day impact
- short_term: 1-7 days impact  
- medium_term: 1-4 weeks impact
- long_term: > 1 month impact

Entity types:
- ticker: Stock ticker symbol (e.g., AAPL)
- company: Company name
- person: Person name (e.g., Fed officials)
- topic: Market theme (e.g., inflation, earnings)
- macro_series: Economic data series (e.g., CPI, GDP)
"""

EXTRACTION_USER_PROMPT = """Analyze this document and extract structured information:

SOURCE: {source_id}
TITLE: {title}
PUBLISHED: {published_at}

CONTENT:
{content}

{format_instructions}
"""


class ExtractorAgent:
    """Agent for LLM-based structured extraction."""

    def __init__(
        self,
        model: str | None = None,
        temperature: float = 0.0,
        max_retries: int = 2,
    ) -> None:
        """Initialize Extractor Agent.

        Args:
            model: LLM model to use (defaults to settings)
            temperature: LLM temperature
            max_retries: Max retries on extraction failure
        """
        settings = get_settings()
        self.model_name = model or settings.llm_model
        self.temperature = temperature
        self.max_retries = max_retries

        self._llm: ChatOpenAI | None = None
        self._parser = PydanticOutputParser(pydantic_object=ExtractionOutput)
        self._prompt = ChatPromptTemplate.from_messages([
            ("system", EXTRACTION_SYSTEM_PROMPT),
            ("user", EXTRACTION_USER_PROMPT),
        ])

        self._extracted_count = 0
        self._failed_count = 0

        logger.info(
            "extractor_initialized",
            model=self.model_name,
            temperature=temperature,
        )

    @property
    def llm(self) -> ChatOpenAI:
        """Get or create LLM instance."""
        if self._llm is None:
            settings = get_settings()
            self._llm = ChatOpenAI(
                model=self.model_name,
                temperature=self.temperature,
                max_tokens=settings.llm_max_tokens,
                api_key=settings.openai_api_key,
            )
        return self._llm

    async def extract(self, document: DocumentSignal) -> ExtractedSignal:
        """Extract structured data from a document.

        Args:
            document: Normalized document

        Returns:
            ExtractedSignal with structured data
        """
        content = document.normalized_content or document.raw_content

        for attempt in range(self.max_retries + 1):
            try:
                output = await self._call_llm(document, content)
                signal = self._create_signal(document, output)
                self._extracted_count += 1

                logger.debug(
                    "extraction_completed",
                    doc_id=document.doc_id,
                    sentiment=signal.sentiment.score,
                    drivers=len(signal.key_drivers),
                )

                return signal

            except Exception as e:
                logger.warning(
                    "extraction_attempt_failed",
                    doc_id=document.doc_id,
                    attempt=attempt + 1,
                    error=str(e),
                )
                if attempt == self.max_retries:
                    self._failed_count += 1
                    return self._create_fallback_signal(document, str(e))

        # Should not reach here
        return self._create_fallback_signal(document, "Max retries exceeded")

    async def _call_llm(
        self, document: DocumentSignal, content: str
    ) -> ExtractionOutput:
        """Call LLM for extraction.

        Args:
            document: Source document
            content: Content to analyze

        Returns:
            Parsed extraction output
        """
        # Truncate content if too long
        max_content_length = 8000
        if len(content) > max_content_length:
            content = content[:max_content_length] + "\n\n[Content truncated...]"

        # Format prompt
        prompt_value = self._prompt.format_messages(
            source_id=document.source_id,
            title=document.title,
            published_at=document.published_at.isoformat(),
            content=content,
            format_instructions=self._parser.get_format_instructions(),
        )

        # Call LLM
        response = await self.llm.ainvoke(prompt_value)

        # Parse response
        return self._parser.parse(response.content)

    def _create_signal(
        self, document: DocumentSignal, output: ExtractionOutput
    ) -> ExtractedSignal:
        """Create ExtractedSignal from LLM output.

        Args:
            document: Source document
            output: LLM extraction output

        Returns:
            ExtractedSignal instance
        """
        # Create sentiment result
        sentiment = SentimentResult.from_score(
            score=output.sentiment_score,
            confidence=output.sentiment_confidence,
        )

        # Parse time horizon
        try:
            time_horizon = TimeHorizon(output.time_horizon.lower())
        except ValueError:
            time_horizon = TimeHorizon.SHORT_TERM

        # Parse key drivers
        key_drivers = []
        for driver_data in output.key_drivers:
            if driver_data.get("driver") and driver_data.get("snippet"):
                key_drivers.append(KeyDriver(
                    driver=driver_data["driver"],
                    snippet=driver_data["snippet"],
                    evidence_url=document.url,
                    evidence_level=EvidenceLevel.DIRECT_QUOTE,
                ))

        # Parse entities
        entities = []
        for entity_data in output.entities:
            try:
                entity_type = EntityType(entity_data.get("type", "topic").lower())
                entities.append(Entity(
                    entity_type=entity_type,
                    value=entity_data.get("value", ""),
                ))
            except ValueError:
                continue

        return ExtractedSignal(
            signal_id=ExtractedSignal.create_signal_id(document.doc_id),
            doc_id=document.doc_id,
            source_id=document.source_id,
            published_at=document.published_at,
            extracted_at=datetime.now(timezone.utc),
            sentiment=sentiment,
            entities=entities,
            key_drivers=key_drivers,
            time_horizon=time_horizon,
            summary=output.summary,
            is_valid=True,
        )

    def _create_fallback_signal(
        self, document: DocumentSignal, error: str
    ) -> ExtractedSignal:
        """Create fallback signal when extraction fails.

        Args:
            document: Source document
            error: Error message

        Returns:
            Invalid ExtractedSignal
        """
        return ExtractedSignal(
            signal_id=ExtractedSignal.create_signal_id(document.doc_id),
            doc_id=document.doc_id,
            source_id=document.source_id,
            published_at=document.published_at,
            extracted_at=datetime.now(timezone.utc),
            sentiment=SentimentResult(
                label=SentimentLabel.NEUTRAL,
                score=0.0,
                confidence=0.0,
            ),
            entities=[],
            key_drivers=[],
            time_horizon=TimeHorizon.SHORT_TERM,
            summary=None,
            is_valid=False,
            rejection_reason=f"Extraction failed: {error}",
        )

    async def extract_batch(
        self, documents: list[DocumentSignal]
    ) -> list[ExtractedSignal]:
        """Extract from a batch of documents.

        Args:
            documents: Documents to process

        Returns:
            List of extracted signals
        """
        signals = []

        for doc in documents:
            signal = await self.extract(doc)
            signals.append(signal)

        logger.info(
            "batch_extraction_completed",
            total=len(documents),
            successful=sum(1 for s in signals if s.is_valid),
            failed=sum(1 for s in signals if not s.is_valid),
        )

        return signals

    @property
    def stats(self) -> dict[str, int]:
        """Get extraction statistics."""
        return {
            "extracted": self._extracted_count,
            "failed": self._failed_count,
        }

    def reset_stats(self) -> None:
        """Reset extraction statistics."""
        self._extracted_count = 0
        self._failed_count = 0



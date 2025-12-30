"""Document and Signal schemas for structured data extraction."""

from datetime import datetime
from enum import Enum
from typing import Any
import hashlib

from pydantic import BaseModel, Field, field_validator, model_validator


class SentimentLabel(str, Enum):
    """Sentiment classification labels."""

    VERY_BEARISH = "very_bearish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    BULLISH = "bullish"
    VERY_BULLISH = "very_bullish"


class TimeHorizon(str, Enum):
    """Time horizon for the signal."""

    IMMEDIATE = "immediate"  # < 1 day
    SHORT_TERM = "short_term"  # 1-7 days
    MEDIUM_TERM = "medium_term"  # 1-4 weeks
    LONG_TERM = "long_term"  # > 1 month


class EvidenceLevel(str, Enum):
    """Level of evidence supporting a driver."""

    DIRECT_QUOTE = "direct_quote"  # Exact quote from source
    PARAPHRASE = "paraphrase"  # Close paraphrase
    INFERENCE = "inference"  # Reasonable inference


class EntityType(str, Enum):
    """Type of entity extracted."""

    TICKER = "ticker"
    COMPANY = "company"
    PERSON = "person"
    TOPIC = "topic"
    MACRO_SERIES = "macro_series"
    SECTOR = "sector"


class Entity(BaseModel):
    """Extracted entity from document."""

    entity_type: EntityType = Field(description="Type of entity")
    value: str = Field(description="Entity value", min_length=1)
    confidence: float = Field(
        default=1.0,
        description="Confidence score (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )

    def __hash__(self) -> int:
        return hash((self.entity_type, self.value))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Entity):
            return False
        return self.entity_type == other.entity_type and self.value == other.value


class SentimentResult(BaseModel):
    """Sentiment analysis result."""

    label: SentimentLabel = Field(description="Sentiment classification")
    score: float = Field(
        description="Sentiment score (-1.0 to 1.0)",
        ge=-1.0,
        le=1.0,
    )
    confidence: float = Field(
        default=1.0,
        description="Confidence in classification (0.0-1.0)",
        ge=0.0,
        le=1.0,
    )

    @classmethod
    def from_score(cls, score: float, confidence: float = 1.0) -> "SentimentResult":
        """Create SentimentResult from numeric score.

        Args:
            score: Sentiment score (-1.0 to 1.0)
            confidence: Confidence level

        Returns:
            SentimentResult with appropriate label
        """
        if score <= -0.6:
            label = SentimentLabel.VERY_BEARISH
        elif score <= -0.2:
            label = SentimentLabel.BEARISH
        elif score <= 0.2:
            label = SentimentLabel.NEUTRAL
        elif score <= 0.6:
            label = SentimentLabel.BULLISH
        else:
            label = SentimentLabel.VERY_BULLISH

        return cls(label=label, score=score, confidence=confidence)


class KeyDriver(BaseModel):
    """Key driver with required evidence."""

    driver: str = Field(
        description="Driver description",
        min_length=10,
        max_length=500,
    )
    snippet: str = Field(
        description="Evidence snippet from source (REQUIRED)",
        min_length=10,
        max_length=1000,
    )
    evidence_url: str | None = Field(
        default=None,
        description="URL to source evidence",
    )
    evidence_level: EvidenceLevel = Field(
        default=EvidenceLevel.PARAPHRASE,
        description="Level of evidence",
    )

    @field_validator("snippet")
    @classmethod
    def snippet_not_empty(cls, v: str) -> str:
        """Ensure snippet is not just whitespace."""
        if not v.strip():
            raise ValueError("Snippet cannot be empty or whitespace")
        return v.strip()


class QualityMetadata(BaseModel):
    """Quality and deduplication metadata."""

    dedup_key: str = Field(description="Hash key for deduplication")
    is_repeat: bool = Field(
        default=False,
        description="Whether this is a repeat of existing content",
    )
    language: str = Field(
        default="en",
        description="Detected language code",
    )
    word_count: int = Field(
        default=0,
        description="Word count of content",
        ge=0,
    )


class DocumentSignal(BaseModel):
    """Raw document from a source before extraction."""

    doc_id: str = Field(description="Unique document identifier (hash)")
    source_id: str = Field(description="Source identifier")
    published_at: datetime = Field(description="Publication timestamp")
    ingested_at: datetime = Field(description="Ingestion timestamp")
    url: str | None = Field(default=None, description="Source URL")
    title: str = Field(description="Document title", min_length=1)
    raw_content: str = Field(description="Raw content text")
    normalized_content: str | None = Field(
        default=None,
        description="Cleaned/normalized content",
    )
    quality: QualityMetadata | None = Field(
        default=None,
        description="Quality metadata",
    )

    @classmethod
    def create_doc_id(cls, source_id: str, url: str | None, content: str) -> str:
        """Create unique document ID from content hash.

        Args:
            source_id: Source identifier
            url: Document URL
            content: Document content

        Returns:
            SHA-256 hash as document ID
        """
        data = f"{source_id}:{url or ''}:{content[:500]}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]


class ExtractedSignal(BaseModel):
    """Extracted signal from a document with structured data."""

    signal_id: str = Field(description="Unique signal identifier")
    doc_id: str = Field(description="Reference to source document")
    source_id: str = Field(description="Source identifier")
    published_at: datetime = Field(description="Original publication timestamp")
    extracted_at: datetime = Field(description="Extraction timestamp")

    # Extracted data
    sentiment: SentimentResult = Field(description="Sentiment analysis result")
    entities: list[Entity] = Field(
        default_factory=list,
        description="Extracted entities",
    )
    key_drivers: list[KeyDriver] = Field(
        default_factory=list,
        description="Key drivers with evidence",
    )
    time_horizon: TimeHorizon = Field(
        default=TimeHorizon.SHORT_TERM,
        description="Signal time horizon",
    )
    summary: str | None = Field(
        default=None,
        description="Brief summary of the signal",
        max_length=500,
    )

    # Validation
    is_valid: bool = Field(
        default=True,
        description="Whether signal passed quality gate",
    )
    rejection_reason: str | None = Field(
        default=None,
        description="Reason for rejection if invalid",
    )

    @model_validator(mode="after")
    def validate_drivers_have_snippets(self) -> "ExtractedSignal":
        """Ensure all drivers have valid snippets."""
        for driver in self.key_drivers:
            if not driver.snippet or not driver.snippet.strip():
                self.is_valid = False
                self.rejection_reason = "Driver missing evidence snippet"
                break
        return self

    @property
    def valid_drivers(self) -> list[KeyDriver]:
        """Get only drivers with valid evidence."""
        return [d for d in self.key_drivers if d.snippet and d.snippet.strip()]

    @classmethod
    def create_signal_id(cls, doc_id: str, index: int = 0) -> str:
        """Create signal ID from document ID.

        Args:
            doc_id: Document identifier
            index: Index if multiple signals from same doc

        Returns:
            Signal identifier
        """
        return f"{doc_id}-s{index:02d}"



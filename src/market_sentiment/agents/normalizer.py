"""Normalizer Agent for cleaning and standardizing documents."""

import hashlib
import re
from datetime import datetime, timezone
from typing import Any

from bs4 import BeautifulSoup

from market_sentiment.schemas.document_signal import DocumentSignal, QualityMetadata
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)

# HTML entities to clean
HTML_ENTITIES = {
    "&nbsp;": " ",
    "&amp;": "&",
    "&lt;": "<",
    "&gt;": ">",
    "&quot;": '"',
    "&#39;": "'",
    "&apos;": "'",
}

# Patterns to remove
BOILERPLATE_PATTERNS = [
    r"Click here to .*",
    r"Read more at .*",
    r"Subscribe to .*",
    r"Follow us on .*",
    r"Share this .*",
    r"Copyright \d{4}.*",
    r"All rights reserved.*",
    r"\[email protected\]",
    r"Terms of (Use|Service).*",
    r"Privacy Policy.*",
]


class NormalizerAgent:
    """Agent for normalizing and cleaning documents."""

    def __init__(self, detect_language: bool = True) -> None:
        """Initialize Normalizer Agent.

        Args:
            detect_language: Whether to detect document language
        """
        self.detect_language = detect_language
        self._processed_count = 0
        self._duplicate_count = 0

        logger.info("normalizer_initialized", detect_language=detect_language)

    def normalize(self, document: DocumentSignal) -> DocumentSignal:
        """Normalize a single document.

        Args:
            document: Document to normalize

        Returns:
            Normalized document with quality metadata
        """
        # Clean HTML
        cleaned_content = self._clean_html(document.raw_content)

        # Remove boilerplate
        cleaned_content = self._remove_boilerplate(cleaned_content)

        # Normalize whitespace
        cleaned_content = self._normalize_whitespace(cleaned_content)

        # Calculate dedup hash
        dedup_hash = self._calculate_hash(cleaned_content)

        # Detect language (simple heuristic)
        language = self._detect_language(cleaned_content) if self.detect_language else "en"

        # Count words
        word_count = len(cleaned_content.split())

        # Create quality metadata
        quality = QualityMetadata(
            dedup_key=dedup_hash,
            is_repeat=False,  # Will be set by dedup check
            language=language,
            word_count=word_count,
        )

        # Update document
        document.normalized_content = cleaned_content
        document.quality = quality

        self._processed_count += 1

        logger.debug(
            "document_normalized",
            doc_id=document.doc_id,
            word_count=word_count,
            language=language,
        )

        return document

    def normalize_batch(
        self,
        documents: list[DocumentSignal],
        existing_hashes: set[str] | None = None,
    ) -> list[DocumentSignal]:
        """Normalize a batch of documents with deduplication.

        Args:
            documents: Documents to normalize
            existing_hashes: Set of existing hashes for dedup

        Returns:
            Normalized and deduplicated documents
        """
        existing_hashes = existing_hashes or set()
        seen_hashes: set[str] = set()
        results: list[DocumentSignal] = []

        for doc in documents:
            normalized = self.normalize(doc)

            if normalized.quality is None:
                continue

            dedup_key = normalized.quality.dedup_key

            # Check for duplicates
            if dedup_key in existing_hashes or dedup_key in seen_hashes:
                normalized.quality.is_repeat = True
                self._duplicate_count += 1
                logger.debug(
                    "duplicate_detected",
                    doc_id=doc.doc_id,
                    dedup_key=dedup_key,
                )
                continue

            seen_hashes.add(dedup_key)
            results.append(normalized)

        logger.info(
            "batch_normalized",
            input_count=len(documents),
            output_count=len(results),
            duplicates=len(documents) - len(results),
        )

        return results

    def _clean_html(self, content: str) -> str:
        """Remove HTML tags and decode entities.

        Args:
            content: Raw HTML content

        Returns:
            Cleaned text
        """
        if not content:
            return ""

        # Parse with BeautifulSoup
        soup = BeautifulSoup(content, "lxml")

        # Remove script and style elements
        for element in soup(["script", "style", "meta", "link", "noscript"]):
            element.decompose()

        # Get text
        text = soup.get_text(separator=" ")

        # Decode HTML entities
        for entity, replacement in HTML_ENTITIES.items():
            text = text.replace(entity, replacement)

        return text

    def _remove_boilerplate(self, content: str) -> str:
        """Remove common boilerplate text.

        Args:
            content: Text content

        Returns:
            Content with boilerplate removed
        """
        for pattern in BOILERPLATE_PATTERNS:
            content = re.sub(pattern, "", content, flags=re.IGNORECASE)

        return content

    def _normalize_whitespace(self, content: str) -> str:
        """Normalize whitespace in content.

        Args:
            content: Text content

        Returns:
            Content with normalized whitespace
        """
        # Replace multiple spaces with single space
        content = re.sub(r"[ \t]+", " ", content)

        # Replace multiple newlines with double newline
        content = re.sub(r"\n\s*\n+", "\n\n", content)

        # Strip leading/trailing whitespace per line
        lines = [line.strip() for line in content.split("\n")]
        content = "\n".join(lines)

        # Strip overall
        return content.strip()

    def _calculate_hash(self, content: str) -> str:
        """Calculate content hash for deduplication.

        Args:
            content: Normalized content

        Returns:
            SHA-256 hash (first 16 chars)
        """
        # Normalize for hashing: lowercase, remove extra whitespace
        normalized = re.sub(r"\s+", " ", content.lower().strip())
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def _detect_language(self, content: str) -> str:
        """Simple language detection.

        Args:
            content: Text content

        Returns:
            Language code (defaults to 'en')
        """
        # Simple heuristic based on common words
        content_lower = content.lower()

        # Check for common non-English indicators
        spanish_words = ["el", "la", "de", "que", "en", "los", "del"]
        french_words = ["le", "la", "de", "et", "les", "des", "du"]
        german_words = ["der", "die", "und", "in", "den", "von"]

        words = content_lower.split()[:100]  # Check first 100 words

        spanish_count = sum(1 for w in words if w in spanish_words)
        french_count = sum(1 for w in words if w in french_words)
        german_count = sum(1 for w in words if w in german_words)

        if spanish_count > 5:
            return "es"
        if french_count > 5:
            return "fr"
        if german_count > 5:
            return "de"

        return "en"

    def filter_english_only(
        self, documents: list[DocumentSignal]
    ) -> list[DocumentSignal]:
        """Filter to only English documents.

        Args:
            documents: Documents to filter

        Returns:
            English-only documents
        """
        english = []
        for doc in documents:
            if doc.quality and doc.quality.language == "en":
                english.append(doc)
            else:
                logger.debug(
                    "non_english_filtered",
                    doc_id=doc.doc_id,
                    language=doc.quality.language if doc.quality else "unknown",
                )

        return english

    @property
    def stats(self) -> dict[str, int]:
        """Get processing statistics."""
        return {
            "processed": self._processed_count,
            "duplicates": self._duplicate_count,
        }

    def reset_stats(self) -> None:
        """Reset processing statistics."""
        self._processed_count = 0
        self._duplicate_count = 0



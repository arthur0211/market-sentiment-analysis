"""Quality Gate Agent for validating extracted signals."""

from typing import Any

from market_sentiment.schemas.document_signal import ExtractedSignal, KeyDriver
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


class ValidationResult:
    """Result of signal validation."""

    def __init__(
        self,
        is_valid: bool,
        errors: list[str] | None = None,
        warnings: list[str] | None = None,
    ) -> None:
        """Initialize validation result.

        Args:
            is_valid: Whether signal passed validation
            errors: List of validation errors
            warnings: List of warnings (non-blocking)
        """
        self.is_valid = is_valid
        self.errors = errors or []
        self.warnings = warnings or []


class QualityGateAgent:
    """Agent for validating signal quality."""

    def __init__(
        self,
        require_snippets: bool = True,
        min_snippet_length: int = 10,
        max_drivers_without_snippet: int = 0,
        min_confidence: float = 0.1,
    ) -> None:
        """Initialize Quality Gate Agent.

        Args:
            require_snippets: Whether to require snippets for all drivers
            min_snippet_length: Minimum snippet length
            max_drivers_without_snippet: Max drivers allowed without snippet
            min_confidence: Minimum confidence threshold
        """
        self.require_snippets = require_snippets
        self.min_snippet_length = min_snippet_length
        self.max_drivers_without_snippet = max_drivers_without_snippet
        self.min_confidence = min_confidence

        self._valid_count = 0
        self._invalid_count = 0
        self._drivers_rejected = 0

        logger.info(
            "quality_gate_initialized",
            require_snippets=require_snippets,
            min_snippet_length=min_snippet_length,
        )

    def validate(self, signal: ExtractedSignal) -> ValidationResult:
        """Validate a single signal.

        Args:
            signal: Signal to validate

        Returns:
            ValidationResult
        """
        errors: list[str] = []
        warnings: list[str] = []

        # Check if already marked invalid
        if not signal.is_valid:
            errors.append(f"Pre-marked invalid: {signal.rejection_reason}")
            self._invalid_count += 1
            return ValidationResult(is_valid=False, errors=errors)

        # Validate confidence
        if signal.sentiment.confidence < self.min_confidence:
            warnings.append(
                f"Low confidence: {signal.sentiment.confidence:.2f} < {self.min_confidence}"
            )

        # Validate drivers have snippets
        drivers_without_snippets = 0
        valid_drivers: list[KeyDriver] = []

        for driver in signal.key_drivers:
            if not self._validate_driver(driver):
                drivers_without_snippets += 1
                self._drivers_rejected += 1
            else:
                valid_drivers.append(driver)

        if self.require_snippets and drivers_without_snippets > self.max_drivers_without_snippet:
            errors.append(
                f"Too many drivers without valid snippets: {drivers_without_snippets}"
            )

        # Update signal with only valid drivers
        signal.key_drivers = valid_drivers

        # Check if we have any valid content
        if not valid_drivers and not signal.summary:
            warnings.append("No valid drivers or summary")

        # Determine final validity
        is_valid = len(errors) == 0

        if is_valid:
            self._valid_count += 1
        else:
            self._invalid_count += 1
            signal.is_valid = False
            signal.rejection_reason = "; ".join(errors)

        if errors or warnings:
            logger.debug(
                "signal_validated",
                signal_id=signal.signal_id,
                is_valid=is_valid,
                errors=errors,
                warnings=warnings,
            )

        return ValidationResult(is_valid=is_valid, errors=errors, warnings=warnings)

    def _validate_driver(self, driver: KeyDriver) -> bool:
        """Validate a single driver.

        Args:
            driver: Driver to validate

        Returns:
            True if valid
        """
        # Check snippet exists and has minimum length
        if not driver.snippet:
            return False

        snippet = driver.snippet.strip()
        if len(snippet) < self.min_snippet_length:
            return False

        # Check snippet isn't just placeholder text
        placeholder_patterns = [
            "no snippet",
            "snippet not available",
            "n/a",
            "[snippet]",
            "...",
        ]
        if snippet.lower() in placeholder_patterns:
            return False

        return True

    def validate_batch(
        self, signals: list[ExtractedSignal]
    ) -> tuple[list[ExtractedSignal], list[ExtractedSignal]]:
        """Validate a batch of signals.

        Args:
            signals: Signals to validate

        Returns:
            Tuple of (valid_signals, invalid_signals)
        """
        valid: list[ExtractedSignal] = []
        invalid: list[ExtractedSignal] = []

        for signal in signals:
            result = self.validate(signal)
            if result.is_valid:
                valid.append(signal)
            else:
                invalid.append(signal)

        logger.info(
            "batch_validation_completed",
            total=len(signals),
            valid=len(valid),
            invalid=len(invalid),
            drivers_rejected=self._drivers_rejected,
        )

        return valid, invalid

    def filter_valid_only(
        self, signals: list[ExtractedSignal]
    ) -> list[ExtractedSignal]:
        """Filter to only valid signals.

        Args:
            signals: Signals to filter

        Returns:
            Valid signals only
        """
        valid, _ = self.validate_batch(signals)
        return valid

    def get_evidence_rate(self) -> float:
        """Calculate rate of signals with valid evidence.

        Returns:
            Evidence rate (0.0-1.0)
        """
        total = self._valid_count + self._invalid_count
        if total == 0:
            return 1.0
        return self._valid_count / total

    @property
    def stats(self) -> dict[str, Any]:
        """Get validation statistics."""
        return {
            "valid_count": self._valid_count,
            "invalid_count": self._invalid_count,
            "drivers_rejected": self._drivers_rejected,
            "evidence_rate": self.get_evidence_rate(),
        }

    def reset_stats(self) -> None:
        """Reset validation statistics."""
        self._valid_count = 0
        self._invalid_count = 0
        self._drivers_rejected = 0



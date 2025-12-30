"""CBOE VIX Agent for volatility regime data."""

from datetime import datetime, timezone, timedelta
from typing import Any
import io

import pandas as pd

from market_sentiment.agents.sources.base import BaseSourceAgent
from market_sentiment.schemas.source_registry import (
    SourceConfig,
    SourceType,
    ParticipantProfile,
    SignalType,
    FetchPolicy,
)
from market_sentiment.schemas.document_signal import DocumentSignal
from market_sentiment.schemas.snapshot import RegimeData, VIXRegime
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)

# CBOE VIX historical data URL
VIX_HISTORY_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"

# VIX regime thresholds
DEFAULT_VIX_THRESHOLDS = {
    "low": 12.0,
    "normal": 20.0,
    "elevated": 30.0,
    "extreme": 40.0,
}


def get_default_vix_config() -> SourceConfig:
    """Get default VIX configuration."""
    return SourceConfig(
        source_id="cboe_vix",
        name="CBOE VIX Historical Data",
        url=VIX_HISTORY_URL,
        source_type=SourceType.CSV,
        update_cadence="daily",
        participant_profile=ParticipantProfile.REGULATOR,
        signal_type=SignalType.REGIME,
        base_weight=1.0,
        half_life_hours=168,  # 1 week
        reliability_score=0.99,
        manipulation_risk=0.0,
        fetch_policy=FetchPolicy(rate_limit=1),
    )


class VIXAgent(BaseSourceAgent):
    """Agent for fetching and processing VIX data."""

    def __init__(
        self,
        config: SourceConfig | None = None,
        database: Database | None = None,
        thresholds: dict[str, float] | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize VIX Agent.

        Args:
            config: Source configuration (uses default if None)
            database: Database for caching VIX data
            thresholds: Custom VIX regime thresholds
            **kwargs: Additional arguments for BaseSourceAgent
        """
        config = config or get_default_vix_config()
        super().__init__(config=config, **kwargs)

        self.database = database
        self.thresholds = thresholds or DEFAULT_VIX_THRESHOLDS
        self._vix_data: pd.DataFrame | None = None
        self._last_fetch: datetime | None = None

    async def _fetch_impl(self, since: datetime) -> list[DocumentSignal]:
        """Fetch VIX data.

        Note: VIX doesn't produce documents like RSS sources.
        Instead, it updates the internal VIX data cache.

        Args:
            since: Not used for VIX (always fetches latest)

        Returns:
            Empty list (VIX data is accessed via get_regime)
        """
        await self._refresh_vix_data()

        # Generate a document for the latest VIX reading
        if self._vix_data is not None and not self._vix_data.empty:
            regime = self.get_current_regime()
            if regime:
                doc = self._create_vix_document(regime)
                return [doc]

        return []

    async def _refresh_vix_data(self, force: bool = False) -> None:
        """Refresh VIX data from CBOE.

        Args:
            force: Force refresh even if recently fetched
        """
        # Only fetch once per day unless forced
        if not force and self._last_fetch:
            elapsed = datetime.now(timezone.utc) - self._last_fetch
            if elapsed < timedelta(hours=12):
                logger.debug("vix_cache_valid", last_fetch=self._last_fetch.isoformat())
                return

        try:
            response = await self.client.get(self.config.url)
            response.raise_for_status()

            # Parse CSV
            df = pd.read_csv(io.StringIO(response.text))

            # Standardize column names
            df.columns = df.columns.str.strip().str.upper()

            # Parse date column
            if "DATE" in df.columns:
                df["DATE"] = pd.to_datetime(df["DATE"])
                df = df.sort_values("DATE", ascending=True)

            self._vix_data = df
            self._last_fetch = datetime.now(timezone.utc)

            # Cache to database if available
            if self.database:
                self._save_to_database()

            logger.info(
                "vix_data_refreshed",
                rows=len(df),
                latest_date=df["DATE"].max().isoformat() if "DATE" in df.columns else "unknown",
            )

        except Exception as e:
            logger.error("vix_fetch_failed", error=str(e))
            # Try to load from database cache
            if self.database:
                self._load_from_database()

    def _save_to_database(self) -> None:
        """Save VIX data to database cache."""
        if self._vix_data is None or self.database is None:
            return

        for _, row in self._vix_data.tail(30).iterrows():  # Save last 30 days
            try:
                self.database.upsert_vix(
                    date=row["DATE"],
                    open_price=row.get("OPEN", 0.0),
                    high_price=row.get("HIGH", 0.0),
                    low_price=row.get("LOW", 0.0),
                    close_price=row.get("CLOSE", 0.0),
                )
            except Exception as e:
                logger.warning("vix_db_save_failed", error=str(e))

    def _load_from_database(self) -> None:
        """Load VIX data from database cache."""
        if self.database is None:
            return

        try:
            history = self.database.get_vix_history(days=30)
            if history:
                self._vix_data = pd.DataFrame(history)
                self._vix_data["DATE"] = pd.to_datetime(self._vix_data["date"])
                logger.info("vix_loaded_from_cache", rows=len(history))
        except Exception as e:
            logger.warning("vix_cache_load_failed", error=str(e))

    def get_current_regime(self) -> RegimeData | None:
        """Get current VIX regime data.

        Returns:
            RegimeData or None if no data available
        """
        if self._vix_data is None or self._vix_data.empty:
            return None

        df = self._vix_data.sort_values("DATE", ascending=False)

        # Get latest values
        latest = df.iloc[0]
        vix_level = float(latest.get("CLOSE", latest.get("close_price", 20.0)))

        # Get previous values for change calculation
        vix_prev_day = None
        vix_5d_ago = None

        if len(df) > 1:
            vix_prev_day = float(df.iloc[1].get("CLOSE", df.iloc[1].get("close_price", vix_level)))

        if len(df) > 5:
            vix_5d_ago = float(df.iloc[5].get("CLOSE", df.iloc[5].get("close_price", vix_level)))

        return RegimeData.from_vix(
            vix_level=vix_level,
            vix_prev_day=vix_prev_day,
            vix_5d_ago=vix_5d_ago,
            thresholds=self.thresholds,
        )

    def get_vix_history(self, days: int = 30) -> list[dict[str, Any]]:
        """Get VIX history for charting.

        Args:
            days: Number of days of history

        Returns:
            List of VIX data points
        """
        if self._vix_data is None or self._vix_data.empty:
            return []

        df = self._vix_data.sort_values("DATE", ascending=False).head(days)

        return [
            {
                "date": row["DATE"].isoformat() if pd.notna(row["DATE"]) else None,
                "close": float(row.get("CLOSE", row.get("close_price", 0))),
                "high": float(row.get("HIGH", row.get("high_price", 0))),
                "low": float(row.get("LOW", row.get("low_price", 0))),
            }
            for _, row in df.iterrows()
        ]

    def classify_regime(self, vix_level: float) -> VIXRegime:
        """Classify VIX level into regime.

        Args:
            vix_level: Current VIX level

        Returns:
            VIXRegime classification
        """
        if vix_level < self.thresholds["low"]:
            return VIXRegime.LOW
        elif vix_level < self.thresholds["normal"]:
            return VIXRegime.NORMAL
        elif vix_level < self.thresholds["elevated"]:
            return VIXRegime.ELEVATED
        else:
            return VIXRegime.EXTREME

    def _create_vix_document(self, regime: RegimeData) -> DocumentSignal:
        """Create a document signal for VIX reading.

        Args:
            regime: Current regime data

        Returns:
            DocumentSignal with VIX information
        """
        title = f"VIX at {regime.vix_level:.2f} - {regime.vix_regime.value.upper()} Regime"

        content = f"""VIX Volatility Index Update

Current Level: {regime.vix_level:.2f}
Regime: {regime.vix_regime.value.upper()}
1-Day Change: {regime.vix_change_1d:+.2f}
5-Day Change: {regime.vix_change_5d:+.2f}
Fear & Greed Indicator: {regime.fear_greed_lite:.1f}/100

Regime Interpretation:
- LOW (<{self.thresholds['low']}): Complacency, potential for volatility spike
- NORMAL ({self.thresholds['low']}-{self.thresholds['normal']}): Balanced market conditions
- ELEVATED ({self.thresholds['normal']}-{self.thresholds['elevated']}): Heightened uncertainty
- EXTREME (>{self.thresholds['elevated']}): Fear/stress in markets
"""

        return self.create_document(
            title=title,
            content=content,
            published_at=datetime.now(timezone.utc),
            url="https://www.cboe.com/tradable_products/vix/",
        )



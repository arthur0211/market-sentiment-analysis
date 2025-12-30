"""Reusable UI components for the dashboard."""

from market_sentiment.ui.components.cards import (
    metric_card_html,
    sentiment_gauge_html,
    regime_badge_html,
    fear_greed_bar_html,
    driver_card_html,
    theme_row_html,
    status_indicator_html,
)
from market_sentiment.ui.components.charts import (
    create_sentiment_gauge,
    create_sentiment_history,
    create_vix_history,
    create_source_health_chart,
    create_pipeline_timeline,
    create_success_rate_gauge,
)
from market_sentiment.ui.components.chat_ui import (
    render_snapshot_card,
    render_drivers_card,
    render_themes_card,
    render_comparison_card,
    render_signals_card,
    format_chat_response,
)
from market_sentiment.ui.components.evidence_viewer import (
    render_evidence_panel,
    render_signal_row,
    render_filters_summary,
)

__all__ = [
    # Cards
    "metric_card_html",
    "sentiment_gauge_html",
    "regime_badge_html",
    "fear_greed_bar_html",
    "driver_card_html",
    "theme_row_html",
    "status_indicator_html",
    # Charts
    "create_sentiment_gauge",
    "create_sentiment_history",
    "create_vix_history",
    "create_source_health_chart",
    "create_pipeline_timeline",
    "create_success_rate_gauge",
    # Chat UI
    "render_snapshot_card",
    "render_drivers_card",
    "render_themes_card",
    "render_comparison_card",
    "render_signals_card",
    "format_chat_response",
    # Evidence
    "render_evidence_panel",
    "render_signal_row",
    "render_filters_summary",
]

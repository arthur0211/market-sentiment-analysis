"""Tests for the Dashboard UI components."""

import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pandas as pd


class TestCardComponents:
    """Tests for card HTML components."""

    def test_metric_card_html_basic(self):
        """Test basic metric card rendering."""
        from market_sentiment.ui.components.cards import metric_card_html

        html = metric_card_html(
            title="Test Metric",
            value=42.5,
        )

        assert "Test Metric" in html
        assert "42.50" in html
        assert "metric-card" in html

    def test_metric_card_html_with_delta(self):
        """Test metric card with delta value."""
        from market_sentiment.ui.components.cards import metric_card_html

        html = metric_card_html(
            title="Sentiment",
            value=50.0,
            delta=5.5,
            delta_label="1h",
        )

        assert "Sentiment" in html
        assert "+5.50" in html
        assert "1h" in html
        assert "positive" in html

    def test_metric_card_html_negative_delta(self):
        """Test metric card with negative delta."""
        from market_sentiment.ui.components.cards import metric_card_html

        html = metric_card_html(
            title="VIX",
            value=25.0,
            delta=-3.2,
        )

        assert "-3.20" in html
        assert "negative" in html

    def test_sentiment_gauge_html(self):
        """Test sentiment gauge rendering."""
        from market_sentiment.ui.components.cards import sentiment_gauge_html

        # Bullish
        html = sentiment_gauge_html(score=50.0)
        assert "Bullish" in html
        assert "#22c55e" in html  # Green color

        # Bearish
        html = sentiment_gauge_html(score=-50.0)
        assert "Bearish" in html
        assert "#ef4444" in html  # Red color

        # Neutral
        html = sentiment_gauge_html(score=0.0)
        assert "Neutral" in html
        assert "#f59e0b" in html  # Amber color

    def test_regime_badge_html(self):
        """Test VIX regime badge rendering."""
        from market_sentiment.ui.components.cards import regime_badge_html

        # Low regime
        html = regime_badge_html("low", vix_level=10.5)
        assert "LOW" in html
        assert "10.50" in html
        assert "#22c55e" in html

        # Extreme regime
        html = regime_badge_html("extreme", vix_level=45.0)
        assert "EXTREME" in html
        assert "45.00" in html
        assert "#ef4444" in html

    def test_fear_greed_bar_html(self):
        """Test Fear & Greed bar rendering."""
        from market_sentiment.ui.components.cards import fear_greed_bar_html

        # Extreme Fear
        html = fear_greed_bar_html(10.0)
        assert "Extreme Fear" in html
        assert "#ef4444" in html

        # Extreme Greed
        html = fear_greed_bar_html(90.0)
        assert "Extreme Greed" in html
        assert "#22c55e" in html

        # Neutral
        html = fear_greed_bar_html(50.0)
        assert "Neutral" in html

    def test_driver_card_html(self):
        """Test driver card rendering."""
        from market_sentiment.ui.components.cards import driver_card_html

        html = driver_card_html(
            driver="Fed raises rates by 25bps",
            impact=0.75,
            snippets=["The Federal Reserve announced..."],
            sources=["fed_press"],
        )

        assert "Fed raises rates" in html
        assert "+0.75" in html
        assert "The Federal Reserve" in html
        assert "fed_press" in html

    def test_status_indicator_html(self):
        """Test status indicator rendering."""
        from market_sentiment.ui.components.cards import status_indicator_html

        # Online
        html = status_indicator_html(is_online=True)
        assert "Online" in html
        assert "#22c55e" in html

        # Offline
        html = status_indicator_html(is_online=False, label="Service Down")
        assert "Service Down" in html
        assert "#ef4444" in html


class TestChartComponents:
    """Tests for chart Plotly components."""

    def test_create_sentiment_gauge(self):
        """Test sentiment gauge chart creation."""
        from market_sentiment.ui.components.charts import create_sentiment_gauge

        fig = create_sentiment_gauge(score=25.5, title="Test Gauge")

        assert fig is not None
        assert fig.data[0].value == 25.5

    def test_create_sentiment_history(self):
        """Test sentiment history chart creation."""
        from market_sentiment.ui.components.charts import create_sentiment_history

        df = pd.DataFrame({
            "timestamp": [
                datetime(2024, 1, 1, 10, 0),
                datetime(2024, 1, 1, 11, 0),
                datetime(2024, 1, 1, 12, 0),
            ],
            "sentiment_index": [10.0, 15.0, 20.0],
        })

        fig = create_sentiment_history(df)

        assert fig is not None
        assert len(fig.data) > 0

    def test_create_sentiment_history_empty(self):
        """Test sentiment history with empty data."""
        from market_sentiment.ui.components.charts import create_sentiment_history

        df = pd.DataFrame()
        fig = create_sentiment_history(df)

        assert fig is not None
        # Should have annotation for no data
        assert len(fig.layout.annotations) > 0

    def test_create_source_health_chart(self):
        """Test source health chart creation."""
        from market_sentiment.ui.components.charts import create_source_health_chart

        source_stats = [
            {"source": "sec_edgar", "signals_24h": 10, "avg_sentiment": 0.5},
            {"source": "fed_press", "signals_24h": 5, "avg_sentiment": -0.2},
        ]

        fig = create_source_health_chart(source_stats)

        assert fig is not None
        assert len(fig.data) > 0

    def test_create_success_rate_gauge(self):
        """Test success rate gauge creation."""
        from market_sentiment.ui.components.charts import create_success_rate_gauge

        # High success rate (green)
        fig = create_success_rate_gauge(rate=95.0)
        assert fig is not None
        assert fig.data[0].value == 95.0

        # Low success rate (red)
        fig = create_success_rate_gauge(rate=50.0)
        assert fig is not None


class TestChatUIComponents:
    """Tests for chat generative UI components."""

    def test_render_snapshot_card(self):
        """Test snapshot card rendering."""
        from market_sentiment.ui.components.chat_ui import render_snapshot_card

        snapshot = {
            "sentiment_index": 25.5,
            "sentiment_label": "Bullish",
            "vix_level": 15.0,
            "vix_regime": "normal",
            "fear_greed_lite": 65.0,
            "timestamp": "2024-01-01 12:00 UTC",
        }

        html = render_snapshot_card(snapshot)

        assert "25.5" in html or "+25.5" in html
        assert "Bullish" in html
        assert "15.0" in html
        assert "NORMAL" in html

    def test_render_drivers_card(self):
        """Test drivers card rendering."""
        from market_sentiment.ui.components.chat_ui import render_drivers_card

        drivers = [
            {
                "driver": "Fed rate decision",
                "impact": 0.8,
                "snippets": ["The Fed raised rates..."],
            },
            {
                "driver": "Jobs report strong",
                "impact": 0.5,
                "snippets": ["Employment increased..."],
            },
        ]

        html = render_drivers_card(drivers)

        assert "Fed rate decision" in html
        assert "Jobs report strong" in html
        assert "#1" in html
        assert "#2" in html

    def test_render_drivers_card_empty(self):
        """Test drivers card with no drivers."""
        from market_sentiment.ui.components.chat_ui import render_drivers_card

        html = render_drivers_card([])

        assert "No drivers available" in html

    def test_render_themes_card(self):
        """Test themes card rendering."""
        from market_sentiment.ui.components.chat_ui import render_themes_card

        themes = [
            {"theme": "Monetary Policy", "contribution": 0.8, "driver_count": 5},
            {"theme": "Labor Market", "contribution": 0.6, "driver_count": 3},
        ]

        html = render_themes_card(themes)

        assert "Monetary Policy" in html
        assert "Labor Market" in html

    def test_render_comparison_card(self):
        """Test period comparison card rendering."""
        from market_sentiment.ui.components.chat_ui import render_comparison_card

        comparison = {
            "period1": {
                "hours_ago": 1,
                "sentiment_index": 30.0,
                "vix_level": 15.0,
            },
            "period2": {
                "hours_ago": 6,
                "sentiment_index": 20.0,
                "vix_level": 18.0,
            },
            "change": {
                "sentiment_index": 10.0,
                "vix_level": -3.0,
            },
        }

        html = render_comparison_card(comparison)

        assert "Period Comparison" in html
        assert "+10.0" in html
        assert "-3.0" in html

    def test_format_chat_response(self):
        """Test chat response formatting."""
        from market_sentiment.ui.components.chat_ui import format_chat_response

        # Test with drivers
        result = format_chat_response(
            "query_signals",
            {"top_drivers": [{"driver": "Test", "impact": 0.5, "snippets": []}]},
        )
        assert result is not None

        # Test with error
        result = format_chat_response("query_signals", {"error": "Not found"})
        assert result is None


class TestEvidenceViewer:
    """Tests for evidence viewer components."""

    def test_render_evidence_panel(self):
        """Test evidence panel rendering."""
        from market_sentiment.ui.components.evidence_viewer import render_evidence_panel

        html = render_evidence_panel(
            title="SEC Filing 8-K",
            source="sec_edgar",
            timestamp="2024-01-01 12:00:00",
            sentiment_label="bullish",
            sentiment_score=0.75,
            snippet="The company reported record earnings...",
            url="https://sec.gov/filing/123",
            drivers=["Strong Q4 results", "Guidance raised"],
        )

        assert "SEC Filing 8-K" in html
        assert "sec_edgar" in html
        assert "bullish" in html
        assert "record earnings" in html
        assert "View Original" in html
        assert "Strong Q4 results" in html

    def test_render_evidence_panel_no_url(self):
        """Test evidence panel without URL."""
        from market_sentiment.ui.components.evidence_viewer import render_evidence_panel

        html = render_evidence_panel(
            title="Test",
            source="test",
            timestamp="2024-01-01",
            sentiment_label="neutral",
            sentiment_score=0.0,
            snippet="Test snippet",
        )

        assert "Test" in html
        assert "View Original" not in html

    def test_render_filters_summary(self):
        """Test filters summary rendering."""
        from market_sentiment.ui.components.evidence_viewer import render_filters_summary

        html = render_filters_summary(
            source_filter="sec_edgar",
            time_window="24h",
            sentiment_filter="bullish",
            total_results=42,
        )

        assert "sec_edgar" in html
        assert "24h" in html
        assert "bullish" in html
        assert "42 results" in html

    def test_render_filters_summary_no_filters(self):
        """Test filters summary with no filters."""
        from market_sentiment.ui.components.evidence_viewer import render_filters_summary

        html = render_filters_summary(
            source_filter="all",
            time_window="",
            sentiment_filter="all",
            total_results=0,
        )

        assert "No filters applied" in html


class TestDashboardCreation:
    """Tests for dashboard creation and structure."""

    @patch("market_sentiment.ui.dashboard.Database")
    @patch("market_sentiment.ui.dashboard.PersistenceLayer")
    def test_create_dashboard(self, mock_pers, mock_db):
        """Test dashboard creation."""
        from market_sentiment.ui.dashboard import create_dashboard

        mock_db_instance = MagicMock()
        mock_pers_instance = MagicMock()
        mock_db.return_value = mock_db_instance
        mock_pers.return_value = mock_pers_instance

        # Mock methods
        mock_pers_instance.get_latest_snapshot.return_value = None
        mock_pers_instance.get_snapshot_history.return_value = []
        mock_db_instance.get_signals_since.return_value = []
        mock_db_instance.get_pipeline_runs.return_value = []
        mock_db_instance.get_stats.return_value = {}

        demo = create_dashboard()

        assert demo is not None
        # Check it's a Gradio Blocks instance
        assert hasattr(demo, "launch")


class TestStylesModule:
    """Tests for the styles module."""

    def test_dashboard_css_exists(self):
        """Test that dashboard CSS is defined."""
        from market_sentiment.ui.styles import DASHBOARD_CSS

        assert DASHBOARD_CSS is not None
        assert len(DASHBOARD_CSS) > 0
        assert "--primary-bg" in DASHBOARD_CSS
        assert "--bullish" in DASHBOARD_CSS
        assert "--bearish" in DASHBOARD_CSS

    def test_css_contains_key_classes(self):
        """Test CSS contains key styling classes."""
        from market_sentiment.ui.styles import DASHBOARD_CSS

        key_classes = [
            ".metric-card",
            ".sentiment-bullish",
            ".sentiment-bearish",
            ".regime-badge",
            ".evidence-panel",
        ]

        for cls in key_classes:
            assert cls in DASHBOARD_CSS, f"Missing class: {cls}"


class TestIntegration:
    """Integration tests for the complete dashboard flow."""

    @pytest.fixture
    def mock_snapshot_data(self):
        """Create mock snapshot data."""
        return {
            "snapshot_id": "test-123",
            "timestamp": datetime.now(timezone.utc),
            "sentiment_index": 35.5,
            "sentiment_label": "Bullish",
            "sentiment_change_1h": 2.5,
            "vix_level": 16.5,
            "vix_regime": "normal",
            "fear_greed_lite": 68.0,
            "documents_analyzed": 10,
            "sources_covered": 4,
            "top_themes": [],
            "top_drivers": [],
        }

    def test_components_chain(self, mock_snapshot_data):
        """Test that components can be chained together."""
        from market_sentiment.ui.components import (
            metric_card_html,
            regime_badge_html,
            fear_greed_bar_html,
            create_sentiment_gauge,
        )

        # All components should render without error
        sentiment_card = metric_card_html(
            title="Sentiment",
            value=mock_snapshot_data["sentiment_index"],
            delta=mock_snapshot_data["sentiment_change_1h"],
        )
        assert sentiment_card is not None

        vix_badge = regime_badge_html(
            mock_snapshot_data["vix_regime"],
            mock_snapshot_data["vix_level"],
        )
        assert vix_badge is not None

        fg_bar = fear_greed_bar_html(mock_snapshot_data["fear_greed_lite"])
        assert fg_bar is not None

        gauge = create_sentiment_gauge(mock_snapshot_data["sentiment_index"])
        assert gauge is not None



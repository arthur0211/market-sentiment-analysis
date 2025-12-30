"""Premium Gradio Dashboard for Market Sentiment Analysis."""

from datetime import datetime, timezone, timedelta
from typing import Any
import asyncio

import gradio as gr
import pandas as pd

from market_sentiment.storage.database import Database
from market_sentiment.storage.persistence import PersistenceLayer
from market_sentiment.graphs.chat_graph import chat, create_chat_graph
from market_sentiment.utils.logging import get_logger
from market_sentiment.ui.styles import DASHBOARD_CSS
from market_sentiment.ui.components import (
    metric_card_html,
    sentiment_gauge_html,
    regime_badge_html,
    fear_greed_bar_html,
    driver_card_html,
    create_sentiment_gauge,
    create_sentiment_history,
    create_source_health_chart,
    create_success_rate_gauge,
    render_evidence_panel,
    render_filters_summary,
    render_snapshot_card,
    render_drivers_card,
    render_themes_card,
)
from market_sentiment.ui.components.profile_charts import (
    create_profile_comparison_bars,
    create_profile_gauges,
    create_divergence_gauge,
    create_profile_radar,
    create_profile_drivers_table,
    create_divergence_history,
)

logger = get_logger(__name__)


def create_dashboard(
    database: Database | None = None,
    persistence: PersistenceLayer | None = None,
) -> gr.Blocks:
    """Create the premium Gradio dashboard.

    Args:
        database: Database instance
        persistence: Persistence layer

    Returns:
        Gradio Blocks application
    """
    db = database or Database()
    pers = persistence or PersistenceLayer(database=db)

    # ============================================================
    # DATA FETCHING FUNCTIONS
    # ============================================================

    def get_current_snapshot() -> dict[str, Any]:
        """Get current snapshot data."""
        snapshot = pers.get_latest_snapshot()
        if snapshot is None:
            return {
                "sentiment_index": 0,
                "sentiment_label": "No Data",
                "sentiment_change_1h": 0,
                "vix_level": 20,
                "vix_regime": "unknown",
                "fear_greed_lite": 50,
                "documents_analyzed": 0,
                "sources_covered": 0,
                "top_themes": [],
                "top_drivers": [],
                "timestamp": "N/A",
            }

        return {
            "sentiment_index": snapshot.sentiment_index,
            "sentiment_label": snapshot.sentiment_label,
            "sentiment_change_1h": snapshot.sentiment_change_1h,
            "vix_level": snapshot.regime.vix_level,
            "vix_regime": snapshot.regime.vix_regime.value,
            "fear_greed_lite": snapshot.regime.fear_greed_lite,
            "documents_analyzed": snapshot.documents_analyzed,
            "sources_covered": snapshot.sources_covered,
            "top_themes": [t.model_dump() for t in snapshot.top_themes],
            "top_drivers": [d.model_dump() for d in snapshot.top_drivers],
            "timestamp": snapshot.timestamp.strftime("%Y-%m-%d %H:%M UTC"),
        }

    def get_sentiment_history(hours: int = 24) -> pd.DataFrame:
        """Get sentiment history for plotting."""
        history = pers.get_snapshot_history(hours=hours)

        if not history:
            return pd.DataFrame({
                "timestamp": [datetime.now(timezone.utc)],
                "sentiment_index": [0],
                "vix_level": [20],
            })

        df = pd.DataFrame(history)
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
        return df

    def get_full_snapshot():
        """Get full snapshot object for profile analysis."""
        return pers.get_latest_snapshot()

    def get_divergence_history(hours: int = 24) -> list[dict]:
        """Get divergence history for plotting."""
        history = pers.get_snapshot_history(hours=hours)
        return history

    def get_recent_signals(
        source_filter: str = "all",
        time_hours: int = 24,
        sentiment_filter: str = "all",
        limit: int = 50,
    ) -> list[dict]:
        """Get recent signals with filters."""
        since = datetime.now(timezone.utc) - timedelta(hours=time_hours)
        signals = db.get_signals_since(since=since, valid_only=True, limit=200)

        # Apply filters
        if source_filter != "all":
            signals = [s for s in signals if s.get("source_id") == source_filter]

        if sentiment_filter != "all":
            signals = [s for s in signals if s.get("sentiment_label", "").lower() == sentiment_filter.lower()]

        return signals[:limit]

    def get_pipeline_health() -> dict[str, Any]:
        """Get pipeline health metrics."""
        runs = db.get_pipeline_runs(limit=24)
        stats = db.get_stats()

        return {
            "total_runs": len(runs),
            "successful_runs": sum(1 for r in runs if r.get("status") == "completed"),
            "failed_runs": sum(1 for r in runs if r.get("status") == "failed"),
            "documents_count": stats.get("documents_count", 0),
            "signals_count": stats.get("signals_count", 0),
            "drivers_count": stats.get("drivers_count", 0),
            "snapshots_count": stats.get("snapshots_count", 0),
            "last_run": runs[0] if runs else None,
            "runs": runs,
        }

    def get_source_stats() -> list[dict]:
        """Get stats per source."""
        since = datetime.now(timezone.utc) - timedelta(hours=24)
        signals = db.get_signals_since(since=since, valid_only=True, limit=1000)

        source_stats: dict[str, dict] = {}
        for s in signals:
            src = s.get("source_id", "unknown")
            if src not in source_stats:
                source_stats[src] = {"count": 0, "sentiments": []}
            source_stats[src]["count"] += 1
            source_stats[src]["sentiments"].append(s.get("sentiment_score", 0))

        rows = []
        for src, data in source_stats.items():
            avg = sum(data["sentiments"]) / len(data["sentiments"]) if data["sentiments"] else 0
            rows.append({
                "source": src,
                "signals_24h": data["count"],
                "avg_sentiment": round(avg, 3),
            })

        return rows

    # ============================================================
    # BUILD THE UI
    # ============================================================

    # Custom theme for dark mode
    theme = gr.themes.Base(
        primary_hue="blue",
        secondary_hue="slate",
        neutral_hue="slate",
    ).set(
        body_background_fill="#0a0f1a",
        body_background_fill_dark="#0a0f1a",
        block_background_fill="#111827",
        block_background_fill_dark="#111827",
        border_color_primary="#334155",
        border_color_primary_dark="#334155",
        input_background_fill="#1e293b",
        input_background_fill_dark="#1e293b",
        button_primary_background_fill="linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)",
        button_primary_background_fill_dark="linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)",
    )

    with gr.Blocks(title="Market Sentiment Analysis", theme=theme, css=DASHBOARD_CSS) as demo:

        # Header
        gr.HTML("""
        <div style="text-align: center; padding: 20px 0 30px 0;">
            <h1 style="
                font-size: 2.5rem;
                font-weight: 700;
                background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 50%, #f472b6 100%);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
                margin: 0;
            ">📊 Market Sentiment Analysis</h1>
            <p style="color: #64748b; margin-top: 8px; font-size: 1rem;">
                Real-time market sentiment monitoring with evidence-based analysis
            </p>
        </div>
        """)

        with gr.Tabs() as tabs:
            # ========================================
            # TAB 1: OVERVIEW
            # ========================================
            with gr.Tab("📈 Overview", id="overview"):
                
                # Top metrics row
                with gr.Row(equal_height=True):
                    # Sentiment Gauge
                    with gr.Column(scale=1):
                        sentiment_gauge = gr.Plot(
                            label="Sentiment Index",
                            show_label=False,
                        )

                    # VIX & Regime
                    with gr.Column(scale=1):
                        vix_card = gr.HTML(label="VIX & Regime")

                    # Fear & Greed
                    with gr.Column(scale=1):
                        fear_greed_html = gr.HTML(label="Fear & Greed")

                # Stats row
                with gr.Row():
                    with gr.Column(scale=1):
                        docs_analyzed = gr.Number(
                            label="Documents Analyzed",
                            value=0,
                            interactive=False,
                        )
                    with gr.Column(scale=1):
                        sources_covered = gr.Number(
                            label="Sources Covered",
                            value=0,
                            interactive=False,
                        )
                    with gr.Column(scale=1):
                        last_update = gr.Textbox(
                            label="Last Update",
                            value="N/A",
                            interactive=False,
                        )

                # Sentiment History Chart
                gr.Markdown("### 📉 Sentiment History (24h)")
                sentiment_plot = gr.Plot(show_label=False)

                # Themes and Drivers
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 🏷️ Top Themes")
                        themes_html = gr.HTML()

                    with gr.Column(scale=1):
                        gr.Markdown("### 🎯 Top Drivers")
                        drivers_html = gr.HTML()

                # Refresh button
                refresh_btn = gr.Button(
                    "🔄 Refresh Data",
                    variant="primary",
                    size="lg",
                )

                def refresh_overview():
                    """Refresh all overview components."""
                    snapshot = get_current_snapshot()
                    history = get_sentiment_history()

                    # Create gauge
                    gauge = create_sentiment_gauge(
                        snapshot["sentiment_index"],
                        "Sentiment Index"
                    )

                    # VIX card HTML
                    vix_html = f"""
                    <div style="
                        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
                        border: 1px solid #334155;
                        border-radius: 16px;
                        padding: 24px;
                        text-align: center;
                    ">
                        <div style="color: #64748b; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 12px;">
                            Volatility Index
                        </div>
                        {regime_badge_html(snapshot["vix_regime"], snapshot["vix_level"])}
                    </div>
                    """

                    # Fear & Greed HTML
                    fg_html = f"""
                    <div style="
                        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
                        border: 1px solid #334155;
                        border-radius: 16px;
                        padding: 24px;
                    ">
                        <div style="color: #64748b; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 8px;">
                            Fear & Greed Index
                        </div>
                        {fear_greed_bar_html(snapshot["fear_greed_lite"])}
                    </div>
                    """

                    # History chart
                    history_chart = create_sentiment_history(history)

                    # Themes HTML
                    themes = snapshot["top_themes"][:5]
                    max_contrib = max((t.get("contribution_score", 0) for t in themes), default=1)
                    themes_content = ""
                    for t in themes:
                        bar_width = (t.get("contribution_score", 0) / max_contrib * 100) if max_contrib > 0 else 0
                        themes_content += f"""
                        <div style="
                            display: flex;
                            align-items: center;
                            padding: 12px 0;
                            border-bottom: 1px solid #1e293b;
                        ">
                            <div style="flex: 1; color: #f1f5f9; font-weight: 500;">{t.get("theme", "Unknown")}</div>
                            <div style="width: 120px; margin: 0 12px;">
                                <div style="background: #0a0f1a; height: 6px; border-radius: 3px; overflow: hidden;">
                                    <div style="background: linear-gradient(90deg, #3b82f6, #60a5fa); height: 100%; width: {bar_width}%; border-radius: 3px;"></div>
                                </div>
                            </div>
                            <div style="width: 50px; text-align: right; font-family: 'JetBrains Mono', monospace; color: #94a3b8; font-size: 0.875rem;">
                                {t.get("contribution_score", 0):.2f}
                            </div>
                        </div>
                        """
                    themes_final = f"""
                    <div style="background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); border: 1px solid #334155; border-radius: 16px; padding: 20px;">
                        {themes_content if themes_content else '<p style="color: #64748b;">No themes available</p>'}
                    </div>
                    """

                    # Drivers HTML
                    drivers = snapshot["top_drivers"][:5]
                    drivers_content = ""
                    for d in drivers:
                        impact = d.get("impact_score", 0)
                        impact_color = "#22c55e" if impact >= 0.5 else "#ef4444" if impact <= -0.5 else "#f59e0b"
                        snippets = d.get("snippets", [])
                        snippet_html = ""
                        if snippets:
                            snippet = snippets[0][:150] + ("..." if len(snippets[0]) > 150 else "")
                            snippet_html = f'<div style="background: #0a0f1a; border-left: 3px solid #3b82f6; padding: 8px 12px; margin-top: 8px; border-radius: 0 6px 6px 0; font-size: 0.8rem; color: #94a3b8; font-style: italic;">"{snippet}"</div>'

                        drivers_content += f"""
                        <div style="padding: 12px 0; border-bottom: 1px solid #1e293b;">
                            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                                <span style="color: #f1f5f9; font-weight: 500;">{d.get("driver", "Unknown")[:50]}</span>
                                <span style="color: {impact_color}; font-family: 'JetBrains Mono', monospace; font-weight: 600; margin-left: 12px;">
                                    {impact:+.2f}
                                </span>
                            </div>
                            {snippet_html}
                        </div>
                        """
                    drivers_final = f"""
                    <div style="background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); border: 1px solid #334155; border-radius: 16px; padding: 20px;">
                        {drivers_content if drivers_content else '<p style="color: #64748b;">No drivers available</p>'}
                    </div>
                    """

                    return (
                        gauge,
                        vix_html,
                        fg_html,
                        snapshot["documents_analyzed"],
                        snapshot["sources_covered"],
                        snapshot["timestamp"],
                        history_chart,
                        themes_final,
                        drivers_final,
                    )

                refresh_btn.click(
                    fn=refresh_overview,
                    inputs=[],
                    outputs=[
                        sentiment_gauge,
                        vix_card,
                        fear_greed_html,
                        docs_analyzed,
                        sources_covered,
                        last_update,
                        sentiment_plot,
                        themes_html,
                        drivers_html,
                    ],
                )

            # ========================================
            # TAB 2: PROFILE COMPARISON
            # ========================================
            with gr.Tab("👥 Profile Comparison", id="profiles"):

                gr.Markdown("""
                ### Sentiment by Participant Profile
                
                Compare sentiment across different market participants:
                - **Institutional**: SEC filings, Fed, BLS, BEA (highest weight)
                - **Media**: News sources (Yahoo Finance, MarketWatch, CNBC)
                - **Retail**: Reddit forums (WSB, r/stocks)
                - **Social**: Twitter/X financial accounts
                """)

                # Profile gauges row
                gr.Markdown("### 📊 Current Sentiment by Profile")
                profile_gauges_plot = gr.Plot(show_label=False)

                # Comparison bar chart
                with gr.Row():
                    with gr.Column(scale=2):
                        profile_bars_plot = gr.Plot(show_label=False)
                    with gr.Column(scale=1):
                        profile_radar_plot = gr.Plot(show_label=False)

                # Divergence section
                gr.Markdown("### ⚡ Institutional vs Retail Divergence")
                gr.Markdown("_Large divergence may indicate contrarian opportunity_")
                
                divergence_gauge_plot = gr.Plot(show_label=False)
                
                divergence_interpretation = gr.HTML()

                # Divergence history
                gr.Markdown("### 📈 Divergence History (24h)")
                divergence_history_plot = gr.Plot(show_label=False)

                # Profile drivers table
                gr.Markdown("### 🎯 Top Drivers by Profile")
                profile_drivers_html = gr.HTML()

                # Refresh button
                profile_refresh_btn = gr.Button("🔄 Refresh Profile Data", variant="primary")

                def refresh_profiles():
                    """Refresh profile comparison data."""
                    snapshot = get_full_snapshot()
                    
                    if snapshot is None:
                        empty_msg = '<div style="color: #94A3B8; text-align: center; padding: 40px;">No data available. Run the pipeline first.</div>'
                        import plotly.graph_objects as go
                        empty_fig = go.Figure()
                        empty_fig.update_layout(
                            template="plotly_dark",
                            paper_bgcolor="rgba(0,0,0,0)",
                            plot_bgcolor="rgba(0,0,0,0)",
                            height=200,
                        )
                        return empty_fig, empty_fig, empty_fig, empty_fig, empty_fig, empty_msg, empty_msg
                    
                    # Create charts
                    gauges = create_profile_gauges(snapshot)
                    bars = create_profile_comparison_bars(snapshot)
                    radar = create_profile_radar(snapshot)
                    divergence_gauge = create_divergence_gauge(snapshot)
                    
                    # Get divergence interpretation
                    divergence_val = snapshot.sentiment_divergence
                    interp_color = "#22C55E" if abs(divergence_val) < 20 else "#F59E0B" if abs(divergence_val) < 60 else "#EF4444"
                    
                    if abs(divergence_val) < 20:
                        interp_text = "✅ <b>Aligned</b>: Both institutional and retail investors agree on market direction."
                    elif divergence_val > 60:
                        interp_text = "⚠️ <b>Strong Divergence</b>: Institutions bullish while retail is bearish. Historically, this can indicate a potential bottom."
                    elif divergence_val > 20:
                        interp_text = "📊 <b>Moderate Divergence</b>: Institutions are more optimistic than retail investors."
                    elif divergence_val < -60:
                        interp_text = "⚠️ <b>Strong Divergence</b>: Retail bullish while institutions are bearish. Historically, this can indicate a potential top."
                    else:
                        interp_text = "📊 <b>Moderate Divergence</b>: Retail investors are more optimistic than institutions."
                    
                    interp_html = f'''
                    <div style="
                        background: linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.8) 100%);
                        border: 1px solid {interp_color};
                        border-left: 4px solid {interp_color};
                        border-radius: 8px;
                        padding: 16px 20px;
                        margin: 10px 0;
                    ">
                        <span style="color: #F8FAFC; font-size: 1rem;">{interp_text}</span>
                    </div>
                    '''
                    
                    # Divergence history
                    history = get_divergence_history(24)
                    div_history = create_divergence_history(history)
                    
                    # Profile drivers table
                    drivers_table = create_profile_drivers_table(snapshot)
                    
                    return gauges, bars, radar, divergence_gauge, div_history, interp_html, drivers_table

                profile_refresh_btn.click(
                    fn=refresh_profiles,
                    inputs=[],
                    outputs=[
                        profile_gauges_plot,
                        profile_bars_plot,
                        profile_radar_plot,
                        divergence_gauge_plot,
                        divergence_history_plot,
                        divergence_interpretation,
                        profile_drivers_html,
                    ],
                )

            # ========================================
            # TAB 3: DRILL-DOWN
            # ========================================
            with gr.Tab("🔍 Drill-down", id="drilldown"):

                gr.Markdown("### Filter Signals")

                with gr.Row():
                    source_filter = gr.Dropdown(
                        label="Source",
                        choices=[
                            "all",
                            # Institutional
                            "sec_edgar", "fed_press", "bls_releases", "bea_releases",
                            # Media
                            "news_yahoo_finance", "news_marketwatch", "news_cnbc_top", "news_cnbc_economy",
                            # Retail
                            "reddit_wsb", "reddit_stocks",
                            # Social
                            "twitter_finance",
                            # Market Data
                            "cboe_vix",
                        ],
                        value="all",
                    )
                    time_filter = gr.Dropdown(
                        label="Time Window",
                        choices=[("1 hour", "1"), ("6 hours", "6"), ("12 hours", "12"), ("24 hours", "24")],
                        value="24",
                    )
                    sentiment_filter = gr.Dropdown(
                        label="Sentiment",
                        choices=["all", "bullish", "neutral", "bearish"],
                        value="all",
                    )
                    apply_btn = gr.Button("Apply Filters", variant="primary")

                # Filter summary
                filter_summary = gr.HTML()

                # Signals table
                gr.Markdown("### 📋 Signals")
                signals_table = gr.Dataframe(
                    headers=["ID", "Source", "Sentiment", "Score", "Summary"],
                    datatype=["str", "str", "str", "number", "str"],
                    interactive=False,
                    wrap=True,
                )

                # Evidence panel
                gr.Markdown("### 📄 Evidence Details")
                gr.Markdown("_Select a signal from the table to view its evidence_")

                with gr.Row():
                    with gr.Column(scale=2):
                        evidence_panel = gr.HTML(
                            value='<div style="color: #64748b; padding: 40px; text-align: center;">Select a signal to view evidence</div>'
                        )
                    with gr.Column(scale=1):
                        selected_signal_id = gr.Textbox(
                            label="Selected Signal ID",
                            interactive=False,
                            visible=False,
                        )

                def apply_filters(source: str, time_window: str, sentiment: str):
                    """Apply filters and return signals."""
                    hours = int(time_window)
                    signals = get_recent_signals(
                        source_filter=source,
                        time_hours=hours,
                        sentiment_filter=sentiment,
                    )

                    # Format for dataframe
                    df_data = []
                    for s in signals:
                        df_data.append([
                            s.get("signal_id", "")[:12] + "...",
                            s.get("source_id", "unknown"),
                            s.get("sentiment_label", "neutral"),
                            round(s.get("sentiment_score", 0), 3),
                            (s.get("summary", "") or "")[:80],
                        ])

                    # Filter summary
                    summary = render_filters_summary(
                        source_filter=source,
                        time_window=f"{hours}h",
                        sentiment_filter=sentiment,
                        total_results=len(signals),
                    )

                    return summary, df_data

                apply_btn.click(
                    fn=apply_filters,
                    inputs=[source_filter, time_filter, sentiment_filter],
                    outputs=[filter_summary, signals_table],
                )

                def show_evidence(evt: gr.SelectData, source: str, time_window: str, sentiment: str):
                    """Show evidence for selected signal."""
                    if evt.index is None:
                        return '<div style="color: #64748b; padding: 40px; text-align: center;">Select a signal to view evidence</div>'

                    row_idx = evt.index[0]
                    signals = get_recent_signals(
                        source_filter=source,
                        time_hours=int(time_window),
                        sentiment_filter=sentiment,
                    )

                    if row_idx >= len(signals):
                        return '<div style="color: #64748b;">Signal not found</div>'

                    signal = signals[row_idx]

                    return render_evidence_panel(
                        title=signal.get("title", "Untitled"),
                        source=signal.get("source_id", "unknown"),
                        timestamp=str(signal.get("published_at", "N/A")),
                        sentiment_label=signal.get("sentiment_label", "neutral"),
                        sentiment_score=signal.get("sentiment_score", 0),
                        snippet=signal.get("snippet", "No snippet available"),
                        url=signal.get("url"),
                        drivers=signal.get("drivers"),
                    )

                signals_table.select(
                    fn=show_evidence,
                    inputs=[source_filter, time_filter, sentiment_filter],
                    outputs=[evidence_panel],
                )

            # ========================================
            # TAB 4: HEALTH
            # ========================================
            with gr.Tab("🏥 Health", id="health"):

                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Pipeline Status")
                        success_gauge = gr.Plot(show_label=False)

                        with gr.Row():
                            total_runs = gr.Number(label="Runs (24h)", value=0, interactive=False)
                            failed_runs = gr.Number(label="Failed", value=0, interactive=False)

                    with gr.Column(scale=1):
                        gr.Markdown("### Database Stats")
                        with gr.Row():
                            total_docs = gr.Number(label="Documents", value=0, interactive=False)
                            total_signals = gr.Number(label="Signals", value=0, interactive=False)
                        with gr.Row():
                            total_drivers = gr.Number(label="Drivers", value=0, interactive=False)
                            total_snapshots = gr.Number(label="Snapshots", value=0, interactive=False)

                gr.Markdown("### 📊 Source Health (24h)")
                source_health_plot = gr.Plot(show_label=False)

                health_refresh_btn = gr.Button("🔄 Refresh Health", variant="secondary")

                def refresh_health():
                    """Refresh health data."""
                    health = get_pipeline_health()
                    source_stats = get_source_stats()

                    success_pct = 100
                    if health["total_runs"] > 0:
                        success_pct = (health["successful_runs"] / health["total_runs"]) * 100

                    gauge = create_success_rate_gauge(success_pct)
                    source_chart = create_source_health_chart(source_stats)

                    return (
                        gauge,
                        health["total_runs"],
                        health["failed_runs"],
                        health["documents_count"],
                        health["signals_count"],
                        health["drivers_count"],
                        health["snapshots_count"],
                        source_chart,
                    )

                health_refresh_btn.click(
                    fn=refresh_health,
                    inputs=[],
                    outputs=[
                        success_gauge,
                        total_runs,
                        failed_runs,
                        total_docs,
                        total_signals,
                        total_drivers,
                        total_snapshots,
                        source_health_plot,
                    ],
                )

            # ========================================
            # TAB 5: CHAT
            # ========================================
            with gr.Tab("💬 Chat", id="chat"):

                gr.Markdown("""
                ### Market Sentiment Assistant
                
                Ask questions about market sentiment, drivers, and signals. Examples:
                - "What's the current market sentiment?"
                - "What are the top drivers right now?"
                - "Show me recent SEC filings"
                - "Compare sentiment between now and 6 hours ago"
                """)

                chatbot = gr.Chatbot(
                    label="Conversation",
                    height=450,
                )

                with gr.Row():
                    msg_input = gr.Textbox(
                        placeholder="Ask about market sentiment...",
                        show_label=False,
                        scale=4,
                        container=False,
                    )
                    send_btn = gr.Button("Send", variant="primary", scale=1)

                clear_btn = gr.Button("🗑️ Clear Chat", variant="secondary", size="sm")

                # Chat state
                chat_thread_id = gr.State("default")

                async def respond(message: str, history: list, thread_id: str):
                    """Handle chat message."""
                    if not message.strip():
                        return history, ""

                    # Add user message
                    history.append({"role": "user", "content": message})

                    try:
                        # Get response from chat graph
                        response = await chat(
                            message=message,
                            thread_id=thread_id,
                            database=db,
                        )

                        # Check if response contains structured data for generative UI
                        if isinstance(response, dict):
                            # Format with generative UI
                            if "top_drivers" in response:
                                html = render_drivers_card(response["top_drivers"])
                                history.append({"role": "assistant", "content": html})
                            elif "top_themes" in response:
                                html = render_themes_card(response["top_themes"])
                                history.append({"role": "assistant", "content": html})
                            else:
                                history.append({"role": "assistant", "content": str(response)})
                        else:
                            history.append({"role": "assistant", "content": response})

                    except Exception as e:
                        logger.error("chat_error", error=str(e))
                        history.append({
                            "role": "assistant",
                            "content": f"I encountered an error: {str(e)}. Please try again."
                        })

                    return history, ""

                def clear_chat():
                    """Clear chat history."""
                    return [], "default"

                # Event handlers
                msg_input.submit(
                    fn=respond,
                    inputs=[msg_input, chatbot, chat_thread_id],
                    outputs=[chatbot, msg_input],
                )
                send_btn.click(
                    fn=respond,
                    inputs=[msg_input, chatbot, chat_thread_id],
                    outputs=[chatbot, msg_input],
                )
                clear_btn.click(
                    fn=clear_chat,
                    inputs=[],
                    outputs=[chatbot, chat_thread_id],
                )

        # Auto-refresh on load
        demo.load(
            fn=refresh_overview,
            inputs=[],
            outputs=[
                sentiment_gauge,
                vix_card,
                fear_greed_html,
                docs_analyzed,
                sources_covered,
                last_update,
                sentiment_plot,
                themes_html,
                drivers_html,
            ],
        )

    logger.info("premium_dashboard_created")
    return demo


def launch_dashboard(
    share: bool = False,
    server_port: int = 7860,
    server_name: str = "127.0.0.1",
) -> None:
    """Launch the Gradio dashboard.

    Args:
        share: Whether to create a public link
        server_port: Port to run on
        server_name: Server hostname
    """
    demo = create_dashboard()
    demo.launch(
        share=share,
        server_port=server_port,
        server_name=server_name,
        show_error=True,
    )

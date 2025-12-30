"""Generative UI components for chat responses."""

from typing import Any


def render_snapshot_card(snapshot: dict[str, Any]) -> str:
    """Render a market snapshot as an HTML card.
    
    Args:
        snapshot: Snapshot data dictionary
        
    Returns:
        HTML string for the card
    """
    sentiment = snapshot.get("sentiment_index", 0)
    label = snapshot.get("sentiment_label", "Unknown")
    vix = snapshot.get("vix_level", 0)
    regime = snapshot.get("vix_regime", "unknown")
    fear_greed = snapshot.get("fear_greed_lite", 50)
    timestamp = snapshot.get("timestamp", "N/A")
    
    # Sentiment color
    if sentiment >= 30:
        sent_color = "#22c55e"
    elif sentiment <= -30:
        sent_color = "#ef4444"
    else:
        sent_color = "#f59e0b"
    
    # Regime color
    regime_colors = {
        "low": "#22c55e",
        "normal": "#3b82f6",
        "elevated": "#f59e0b",
        "extreme": "#ef4444",
    }
    regime_color = regime_colors.get(regime.lower(), "#3b82f6")
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 20px;
        margin: 12px 0;
        font-family: 'Inter', sans-serif;
    ">
        <div style="
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
            padding-bottom: 12px;
            border-bottom: 1px solid #334155;
        ">
            <span style="color: #94a3b8; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em;">
                Market Snapshot
            </span>
            <span style="color: #64748b; font-size: 0.75rem;">{timestamp}</span>
        </div>
        
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px;">
            <div style="text-align: center;">
                <div style="
                    font-family: 'JetBrains Mono', monospace;
                    font-size: 1.75rem;
                    font-weight: 700;
                    color: {sent_color};
                ">{sentiment:+.1f}</div>
                <div style="color: #64748b; font-size: 0.75rem; margin-top: 4px;">
                    {label}
                </div>
            </div>
            
            <div style="text-align: center;">
                <div style="
                    font-family: 'JetBrains Mono', monospace;
                    font-size: 1.75rem;
                    font-weight: 700;
                    color: {regime_color};
                ">{vix:.1f}</div>
                <div style="color: #64748b; font-size: 0.75rem; margin-top: 4px;">
                    VIX ({regime.upper()})
                </div>
            </div>
            
            <div style="text-align: center;">
                <div style="
                    font-family: 'JetBrains Mono', monospace;
                    font-size: 1.75rem;
                    font-weight: 700;
                    color: #f1f5f9;
                ">{fear_greed:.0f}</div>
                <div style="color: #64748b; font-size: 0.75rem; margin-top: 4px;">
                    Fear & Greed
                </div>
            </div>
        </div>
    </div>
    '''


def render_drivers_card(drivers: list[dict[str, Any]]) -> str:
    """Render top drivers as an HTML card.
    
    Args:
        drivers: List of driver dictionaries
        
    Returns:
        HTML string for the card
    """
    if not drivers:
        return '<div style="color: #64748b; padding: 16px;">No drivers available.</div>'
    
    drivers_html = ""
    for i, driver in enumerate(drivers[:5], 1):
        name = driver.get("driver", "Unknown")
        impact = driver.get("impact", 0)
        snippets = driver.get("snippets", [])
        
        # Impact color
        if impact >= 0.5:
            impact_color = "#22c55e"
            impact_icon = "↑"
        elif impact <= -0.5:
            impact_color = "#ef4444"
            impact_icon = "↓"
        else:
            impact_color = "#f59e0b"
            impact_icon = "→"
        
        # Snippet preview
        snippet_html = ""
        if snippets:
            snippet = snippets[0][:150] + ("..." if len(snippets[0]) > 150 else "")
            snippet_html = f'''
            <div style="
                background: #0a0f1a;
                border-left: 3px solid #3b82f6;
                padding: 8px 12px;
                margin-top: 8px;
                border-radius: 0 6px 6px 0;
                font-size: 0.8rem;
                color: #94a3b8;
                font-style: italic;
            ">"{snippet}"</div>
            '''
        
        drivers_html += f'''
        <div style="
            padding: 12px 0;
            border-bottom: 1px solid #1e293b;
        ">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="
                        color: #64748b;
                        font-size: 0.75rem;
                        font-weight: 600;
                    ">#{i}</span>
                    <span style="color: #f1f5f9; font-weight: 500;">{name}</span>
                </div>
                <span style="
                    color: {impact_color};
                    font-family: 'JetBrains Mono', monospace;
                    font-weight: 600;
                ">{impact_icon} {abs(impact):.2f}</span>
            </div>
            {snippet_html}
        </div>
        '''
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 20px;
        margin: 12px 0;
    ">
        <div style="
            color: #94a3b8;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 12px;
        ">Top Market Drivers</div>
        {drivers_html}
    </div>
    '''


def render_themes_card(themes: list[dict[str, Any]]) -> str:
    """Render top themes as an HTML card.
    
    Args:
        themes: List of theme dictionaries
        
    Returns:
        HTML string for the card
    """
    if not themes:
        return '<div style="color: #64748b; padding: 16px;">No themes available.</div>'
    
    max_contribution = max(t.get("contribution", 0) for t in themes) if themes else 1
    
    themes_html = ""
    for theme in themes[:5]:
        name = theme.get("theme", "Unknown")
        contribution = theme.get("contribution", 0)
        driver_count = theme.get("driver_count", 0)
        
        bar_width = (contribution / max_contribution * 100) if max_contribution > 0 else 0
        
        themes_html += f'''
        <div style="
            display: flex;
            align-items: center;
            padding: 10px 0;
            border-bottom: 1px solid #1e293b;
        ">
            <div style="flex: 1; color: #f1f5f9; font-weight: 500;">{name}</div>
            <div style="width: 120px; margin: 0 12px;">
                <div style="
                    background: #0a0f1a;
                    height: 6px;
                    border-radius: 3px;
                    overflow: hidden;
                ">
                    <div style="
                        background: linear-gradient(90deg, #3b82f6, #60a5fa);
                        height: 100%;
                        width: {bar_width}%;
                        border-radius: 3px;
                    "></div>
                </div>
            </div>
            <div style="
                width: 50px;
                text-align: right;
                font-family: 'JetBrains Mono', monospace;
                color: #94a3b8;
                font-size: 0.875rem;
            ">{contribution:.2f}</div>
            <div style="
                width: 30px;
                text-align: right;
                color: #64748b;
                font-size: 0.75rem;
            ">{driver_count}</div>
        </div>
        '''
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 20px;
        margin: 12px 0;
    ">
        <div style="
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        ">
            <span style="
                color: #94a3b8;
                font-size: 0.75rem;
                text-transform: uppercase;
                letter-spacing: 0.1em;
            ">Top Themes</span>
            <span style="color: #64748b; font-size: 0.625rem;">Score | Drivers</span>
        </div>
        {themes_html}
    </div>
    '''


def render_comparison_card(comparison: dict[str, Any]) -> str:
    """Render a period comparison as an HTML card.
    
    Args:
        comparison: Comparison data dictionary
        
    Returns:
        HTML string for the card
    """
    period1 = comparison.get("period1", {})
    period2 = comparison.get("period2", {})
    change = comparison.get("change", {})
    
    sent_change = change.get("sentiment_index", 0)
    vix_change = change.get("vix_level", 0)
    
    # Colors for changes
    sent_color = "#22c55e" if sent_change > 0 else "#ef4444" if sent_change < 0 else "#f59e0b"
    vix_color = "#ef4444" if vix_change > 0 else "#22c55e" if vix_change < 0 else "#f59e0b"
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 20px;
        margin: 12px 0;
    ">
        <div style="
            color: #94a3b8;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 16px;
        ">Period Comparison</div>
        
        <table style="width: 100%; border-collapse: collapse; color: #f1f5f9;">
            <thead>
                <tr style="border-bottom: 1px solid #334155;">
                    <th style="text-align: left; padding: 8px 0; color: #64748b; font-weight: 500;">Metric</th>
                    <th style="text-align: right; padding: 8px; color: #64748b; font-weight: 500;">
                        {period1.get("hours_ago", 0)}h ago
                    </th>
                    <th style="text-align: right; padding: 8px; color: #64748b; font-weight: 500;">
                        {period2.get("hours_ago", 0)}h ago
                    </th>
                    <th style="text-align: right; padding: 8px 0; color: #64748b; font-weight: 500;">Change</th>
                </tr>
            </thead>
            <tbody>
                <tr style="border-bottom: 1px solid #1e293b;">
                    <td style="padding: 12px 0;">Sentiment</td>
                    <td style="text-align: right; padding: 12px 8px; font-family: 'JetBrains Mono', monospace;">
                        {period1.get("sentiment_index", 0):+.1f}
                    </td>
                    <td style="text-align: right; padding: 12px 8px; font-family: 'JetBrains Mono', monospace;">
                        {period2.get("sentiment_index", 0):+.1f}
                    </td>
                    <td style="text-align: right; padding: 12px 0; font-family: 'JetBrains Mono', monospace; color: {sent_color};">
                        {sent_change:+.1f}
                    </td>
                </tr>
                <tr>
                    <td style="padding: 12px 0;">VIX</td>
                    <td style="text-align: right; padding: 12px 8px; font-family: 'JetBrains Mono', monospace;">
                        {period1.get("vix_level", 0):.1f}
                    </td>
                    <td style="text-align: right; padding: 12px 8px; font-family: 'JetBrains Mono', monospace;">
                        {period2.get("vix_level", 0):.1f}
                    </td>
                    <td style="text-align: right; padding: 12px 0; font-family: 'JetBrains Mono', monospace; color: {vix_color};">
                        {vix_change:+.1f}
                    </td>
                </tr>
            </tbody>
        </table>
    </div>
    '''


def render_signals_card(signals: list[dict[str, Any]]) -> str:
    """Render signals list as an HTML card.
    
    Args:
        signals: List of signal dictionaries
        
    Returns:
        HTML string for the card
    """
    if not signals:
        return '<div style="color: #64748b; padding: 16px;">No signals found.</div>'
    
    signals_html = ""
    for signal in signals[:5]:
        source = signal.get("source_id", "unknown")
        sentiment = signal.get("sentiment_label", "neutral")
        score = signal.get("sentiment_score", 0)
        summary = signal.get("summary", "")[:100]
        
        # Sentiment color
        sent_colors = {
            "bullish": "#22c55e",
            "very_bullish": "#16a34a",
            "bearish": "#ef4444",
            "very_bearish": "#dc2626",
            "neutral": "#f59e0b",
        }
        sent_color = sent_colors.get(sentiment.lower(), "#f59e0b")
        
        signals_html += f'''
        <div style="
            padding: 12px 0;
            border-bottom: 1px solid #1e293b;
        ">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                <span style="
                    background: #0a0f1a;
                    padding: 2px 8px;
                    border-radius: 4px;
                    font-size: 0.7rem;
                    color: #94a3b8;
                ">{source}</span>
                <span style="
                    color: {sent_color};
                    font-size: 0.75rem;
                    font-weight: 600;
                    text-transform: uppercase;
                ">{sentiment}</span>
            </div>
            <div style="color: #94a3b8; font-size: 0.875rem;">
                {summary}{"..." if len(summary) == 100 else ""}
            </div>
        </div>
        '''
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 20px;
        margin: 12px 0;
    ">
        <div style="
            color: #94a3b8;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 12px;
        ">Recent Signals</div>
        {signals_html}
    </div>
    '''


def format_chat_response(tool_name: str, tool_output: dict[str, Any] | list) -> str | None:
    """Format a tool output as generative UI HTML.
    
    Args:
        tool_name: Name of the tool that was called
        tool_output: Output from the tool
        
    Returns:
        HTML string or None if no special formatting
    """
    if isinstance(tool_output, dict) and "error" in tool_output:
        return None
    
    if tool_name == "get_latest_snapshot" and isinstance(tool_output, dict):
        return render_snapshot_card(tool_output)
    
    if tool_name == "query_signals" and isinstance(tool_output, list):
        return render_signals_card(tool_output)
    
    if tool_name == "compare_periods" and isinstance(tool_output, dict):
        return render_comparison_card(tool_output)
    
    # Check for drivers/themes in output
    if isinstance(tool_output, dict):
        if "top_drivers" in tool_output:
            return render_drivers_card(tool_output["top_drivers"])
        
        if "top_themes" in tool_output:
            return render_themes_card(tool_output["top_themes"])
    
    return None


"""Reusable card components for the dashboard."""

from typing import Any


def metric_card_html(
    title: str,
    value: Any,
    delta: float | None = None,
    delta_label: str = "1h",
    color: str | None = None,
    icon: str = "",
) -> str:
    """Render a metric card as HTML.
    
    Args:
        title: Card title
        value: Main value to display
        delta: Change value (optional)
        delta_label: Label for delta (e.g., "1h", "24h")
        color: Optional color override
        icon: Optional emoji icon
        
    Returns:
        HTML string for the card
    """
    # Format value
    if isinstance(value, float):
        if abs(value) >= 100:
            value_str = f"{value:,.0f}"
        else:
            value_str = f"{value:,.2f}"
    else:
        value_str = str(value)
    
    # Color class based on value or override
    color_style = ""
    if color:
        color_style = f"color: {color};"
    
    # Delta HTML
    delta_html = ""
    if delta is not None:
        delta_class = "positive" if delta >= 0 else "negative"
        delta_sign = "+" if delta >= 0 else ""
        delta_html = f'''
        <div class="metric-delta {delta_class}">
            {delta_sign}{delta:,.2f} ({delta_label})
        </div>
        '''
    
    return f'''
    <div class="metric-card">
        <div class="metric-value" style="{color_style}">
            {icon} {value_str}
        </div>
        <div class="metric-label">{title}</div>
        {delta_html}
    </div>
    '''


def sentiment_gauge_html(score: float, label: str = "") -> str:
    """Render a sentiment gauge as HTML.
    
    Args:
        score: Sentiment score (-100 to +100)
        label: Optional label
        
    Returns:
        HTML string for the gauge
    """
    # Determine color based on score
    if score >= 30:
        color = "#22c55e"
        mood = "Bullish"
    elif score <= -30:
        color = "#ef4444"
        mood = "Bearish"
    else:
        color = "#f59e0b"
        mood = "Neutral"
    
    # Calculate position (0-100 scale where 50 is center)
    position = (score + 100) / 2
    
    return f'''
    <div class="sentiment-gauge">
        <div style="
            background: linear-gradient(90deg, #ef4444 0%, #f59e0b 50%, #22c55e 100%);
            height: 12px;
            border-radius: 6px;
            position: relative;
            margin: 20px 0;
        ">
            <div style="
                position: absolute;
                left: {position}%;
                top: -4px;
                width: 20px;
                height: 20px;
                background: white;
                border: 3px solid {color};
                border-radius: 50%;
                transform: translateX(-50%);
                box-shadow: 0 2px 8px rgba(0,0,0,0.3);
            "></div>
        </div>
        <div style="display: flex; justify-content: space-between; color: #64748b; font-size: 0.75rem;">
            <span>Bearish (-100)</span>
            <span style="color: {color}; font-weight: 600; font-size: 1rem;">{mood}: {score:+.1f}</span>
            <span>Bullish (+100)</span>
        </div>
    </div>
    '''


def regime_badge_html(regime: str, vix_level: float = 0) -> str:
    """Render a VIX regime badge as HTML.
    
    Args:
        regime: Regime name (low, normal, elevated, extreme)
        vix_level: Current VIX level
        
    Returns:
        HTML string for the badge
    """
    regime_lower = regime.lower()
    
    colors = {
        "low": ("#22c55e", "rgba(34, 197, 94, 0.2)"),
        "normal": ("#3b82f6", "rgba(59, 130, 246, 0.2)"),
        "elevated": ("#f59e0b", "rgba(245, 158, 11, 0.2)"),
        "extreme": ("#ef4444", "rgba(239, 68, 68, 0.2)"),
    }
    
    text_color, bg_color = colors.get(regime_lower, colors["normal"])
    
    return f'''
    <div style="
        display: inline-flex;
        align-items: center;
        gap: 8px;
        padding: 8px 16px;
        background: {bg_color};
        border: 1px solid {text_color};
        border-radius: 24px;
        color: {text_color};
        font-weight: 600;
        font-size: 0.875rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    ">
        <span style="font-family: 'JetBrains Mono', monospace; font-size: 1.1rem;">
            {vix_level:.2f}
        </span>
        <span>{regime.upper()}</span>
    </div>
    '''


def fear_greed_bar_html(value: float) -> str:
    """Render a Fear & Greed bar as HTML.
    
    Args:
        value: Fear & Greed value (0-100)
        
    Returns:
        HTML string for the bar
    """
    # Determine label and color
    if value <= 25:
        label = "Extreme Fear"
        color = "#ef4444"
    elif value <= 45:
        label = "Fear"
        color = "#f97316"
    elif value <= 55:
        label = "Neutral"
        color = "#eab308"
    elif value <= 75:
        label = "Greed"
        color = "#84cc16"
    else:
        label = "Extreme Greed"
        color = "#22c55e"
    
    return f'''
    <div style="padding: 16px 0;">
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
            <span style="color: #ef4444; font-size: 0.75rem; font-weight: 500;">FEAR</span>
            <span style="color: {color}; font-weight: 600;">{label}</span>
            <span style="color: #22c55e; font-size: 0.75rem; font-weight: 500;">GREED</span>
        </div>
        <div style="
            background: linear-gradient(90deg, #ef4444 0%, #f97316 25%, #eab308 50%, #84cc16 75%, #22c55e 100%);
            height: 16px;
            border-radius: 8px;
            position: relative;
        ">
            <div style="
                position: absolute;
                left: {value}%;
                top: -6px;
                width: 28px;
                height: 28px;
                background: #0f172a;
                border: 3px solid {color};
                border-radius: 50%;
                transform: translateX(-50%);
                display: flex;
                align-items: center;
                justify-content: center;
                font-family: 'JetBrains Mono', monospace;
                font-size: 0.625rem;
                font-weight: 700;
                color: {color};
                box-shadow: 0 2px 8px rgba(0,0,0,0.4);
            ">{int(value)}</div>
        </div>
    </div>
    '''


def driver_card_html(
    driver: str,
    impact: float,
    snippets: list[str],
    sources: list[str] | None = None,
) -> str:
    """Render a driver card as HTML.
    
    Args:
        driver: Driver text
        impact: Impact score
        snippets: Evidence snippets
        sources: Source IDs
        
    Returns:
        HTML string for the card
    """
    # Impact color
    if impact >= 0.5:
        impact_color = "#22c55e"
    elif impact <= -0.5:
        impact_color = "#ef4444"
    else:
        impact_color = "#f59e0b"
    
    # Snippets HTML
    snippets_html = ""
    for snippet in snippets[:2]:
        snippets_html += f'''
        <div style="
            background: #0a0f1a;
            border-left: 3px solid #3b82f6;
            padding: 12px;
            margin: 8px 0;
            border-radius: 0 8px 8px 0;
            font-size: 0.875rem;
            color: #94a3b8;
            font-style: italic;
        ">"{snippet[:200]}{'...' if len(snippet) > 200 else ''}"</div>
        '''
    
    # Sources HTML
    sources_html = ""
    if sources:
        sources_html = f'''
        <div style="margin-top: 8px; font-size: 0.75rem; color: #64748b;">
            Sources: {', '.join(sources[:3])}
        </div>
        '''
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 16px;
        margin: 8px 0;
    ">
        <div style="display: flex; justify-content: space-between; align-items: flex-start;">
            <div style="color: #f1f5f9; font-weight: 500; flex: 1;">{driver}</div>
            <div style="
                color: {impact_color};
                font-family: 'JetBrains Mono', monospace;
                font-weight: 600;
                margin-left: 16px;
            ">{impact:+.2f}</div>
        </div>
        {snippets_html}
        {sources_html}
    </div>
    '''


def theme_row_html(
    theme: str,
    contribution: float,
    driver_count: int,
    max_contribution: float = 1.0,
) -> str:
    """Render a theme row with progress bar as HTML.
    
    Args:
        theme: Theme name
        contribution: Contribution score
        driver_count: Number of drivers
        max_contribution: Maximum contribution for scaling
        
    Returns:
        HTML string for the row
    """
    # Calculate bar width
    bar_width = min(100, (contribution / max_contribution) * 100) if max_contribution > 0 else 0
    
    return f'''
    <div style="
        display: flex;
        align-items: center;
        padding: 12px 0;
        border-bottom: 1px solid #1e293b;
    ">
        <div style="flex: 1; color: #f1f5f9; font-weight: 500;">{theme}</div>
        <div style="width: 150px; margin: 0 16px;">
            <div style="
                background: #1e293b;
                height: 8px;
                border-radius: 4px;
                overflow: hidden;
            ">
                <div style="
                    background: linear-gradient(90deg, #3b82f6, #60a5fa);
                    height: 100%;
                    width: {bar_width}%;
                    border-radius: 4px;
                "></div>
            </div>
        </div>
        <div style="
            width: 60px;
            text-align: right;
            font-family: 'JetBrains Mono', monospace;
            color: #94a3b8;
        ">{contribution:.2f}</div>
        <div style="
            width: 40px;
            text-align: right;
            color: #64748b;
            font-size: 0.875rem;
        ">{driver_count}</div>
    </div>
    '''


def status_indicator_html(is_online: bool, label: str = "") -> str:
    """Render a status indicator as HTML.
    
    Args:
        is_online: Whether the status is online/healthy
        label: Optional label
        
    Returns:
        HTML string for the indicator
    """
    color = "#22c55e" if is_online else "#ef4444"
    status_text = "Online" if is_online else "Offline"
    
    return f'''
    <div style="display: inline-flex; align-items: center; gap: 8px;">
        <div style="
            width: 10px;
            height: 10px;
            background: {color};
            border-radius: 50%;
            box-shadow: 0 0 8px {color};
        "></div>
        <span style="color: #94a3b8; font-size: 0.875rem;">
            {label or status_text}
        </span>
    </div>
    '''



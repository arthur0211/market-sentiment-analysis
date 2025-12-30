"""Evidence viewer component for drill-down tab."""

from typing import Any


def render_evidence_panel(
    title: str,
    source: str,
    timestamp: str,
    sentiment_label: str,
    sentiment_score: float,
    snippet: str,
    url: str | None = None,
    drivers: list[str] | None = None,
) -> str:
    """Render an evidence panel as HTML.
    
    Args:
        title: Document title
        source: Source ID
        timestamp: Publication timestamp
        sentiment_label: Sentiment classification
        sentiment_score: Sentiment score (-1 to 1)
        snippet: Evidence snippet
        url: Original document URL
        drivers: List of driver texts
        
    Returns:
        HTML string for the panel
    """
    # Sentiment color
    if sentiment_score >= 0.3:
        sent_color = "#22c55e"
    elif sentiment_score <= -0.3:
        sent_color = "#ef4444"
    else:
        sent_color = "#f59e0b"
    
    # URL link
    url_html = ""
    if url:
        url_html = f'''
        <a href="{url}" target="_blank" style="
            display: inline-flex;
            align-items: center;
            gap: 6px;
            color: #3b82f6;
            text-decoration: none;
            font-size: 0.875rem;
            margin-top: 12px;
        ">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>
                <polyline points="15 3 21 3 21 9"></polyline>
                <line x1="10" y1="14" x2="21" y2="3"></line>
            </svg>
            View Original
        </a>
        '''
    
    # Drivers HTML
    drivers_html = ""
    if drivers:
        driver_items = "".join([
            f'<li style="margin: 4px 0; color: #94a3b8;">{d}</li>'
            for d in drivers[:3]
        ])
        drivers_html = f'''
        <div style="margin-top: 16px;">
            <div style="
                color: #64748b;
                font-size: 0.75rem;
                text-transform: uppercase;
                letter-spacing: 0.05em;
                margin-bottom: 8px;
            ">Key Drivers</div>
            <ul style="margin: 0; padding-left: 20px; color: #94a3b8;">
                {driver_items}
            </ul>
        </div>
        '''
    
    return f'''
    <div style="
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 24px;
    ">
        <!-- Header -->
        <div style="margin-bottom: 20px;">
            <div style="
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                margin-bottom: 12px;
            ">
                <h3 style="
                    color: #f1f5f9;
                    font-size: 1.125rem;
                    font-weight: 600;
                    margin: 0;
                    line-height: 1.4;
                ">{title}</h3>
                <span style="
                    background: {sent_color}20;
                    color: {sent_color};
                    padding: 4px 12px;
                    border-radius: 20px;
                    font-size: 0.75rem;
                    font-weight: 600;
                    text-transform: uppercase;
                    white-space: nowrap;
                    margin-left: 12px;
                ">{sentiment_label}</span>
            </div>
            
            <div style="
                display: flex;
                gap: 16px;
                color: #64748b;
                font-size: 0.8rem;
            ">
                <span style="
                    background: #0a0f1a;
                    padding: 4px 8px;
                    border-radius: 4px;
                ">{source}</span>
                <span>{timestamp}</span>
                <span style="
                    font-family: 'JetBrains Mono', monospace;
                    color: {sent_color};
                ">Score: {sentiment_score:+.2f}</span>
            </div>
        </div>
        
        <!-- Snippet -->
        <div style="
            background: #0a0f1a;
            border-left: 4px solid #3b82f6;
            padding: 16px 20px;
            border-radius: 0 12px 12px 0;
            margin: 16px 0;
        ">
            <div style="
                color: #64748b;
                font-size: 0.7rem;
                text-transform: uppercase;
                letter-spacing: 0.1em;
                margin-bottom: 8px;
            ">Evidence Snippet</div>
            <p style="
                color: #94a3b8;
                font-style: italic;
                line-height: 1.6;
                margin: 0;
            ">"{snippet}"</p>
        </div>
        
        {drivers_html}
        {url_html}
    </div>
    '''


def render_signal_row(
    signal_id: str,
    source: str,
    sentiment: str,
    score: float,
    summary: str,
    is_selected: bool = False,
) -> str:
    """Render a signal row for the signals table.
    
    Args:
        signal_id: Signal identifier
        source: Source ID
        sentiment: Sentiment label
        score: Sentiment score
        summary: Brief summary
        is_selected: Whether this row is selected
        
    Returns:
        HTML string for the row
    """
    # Sentiment color
    sent_colors = {
        "bullish": "#22c55e",
        "very_bullish": "#16a34a",
        "bearish": "#ef4444",
        "very_bearish": "#dc2626",
        "neutral": "#f59e0b",
    }
    sent_color = sent_colors.get(sentiment.lower(), "#f59e0b")
    
    selected_style = "background: rgba(59, 130, 246, 0.1); border-left: 3px solid #3b82f6;" if is_selected else ""
    
    return f'''
    <div 
        data-signal-id="{signal_id}"
        style="
            display: grid;
            grid-template-columns: 100px 100px 100px 1fr;
            gap: 16px;
            padding: 12px 16px;
            border-bottom: 1px solid #1e293b;
            cursor: pointer;
            transition: background 0.2s;
            {selected_style}
        "
        onmouseover="this.style.background='rgba(59, 130, 246, 0.05)'"
        onmouseout="this.style.background='{("rgba(59, 130, 246, 0.1)" if is_selected else "transparent")}'"
    >
        <div style="
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            color: #64748b;
            overflow: hidden;
            text-overflow: ellipsis;
        ">{signal_id[:8]}...</div>
        
        <div style="
            background: #0a0f1a;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.75rem;
            color: #94a3b8;
            text-align: center;
        ">{source}</div>
        
        <div style="
            color: {sent_color};
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
        ">{sentiment}</div>
        
        <div style="
            color: #94a3b8;
            font-size: 0.875rem;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        ">{summary}</div>
    </div>
    '''


def render_filters_summary(
    source_filter: str,
    time_window: str,
    sentiment_filter: str | None = None,
    total_results: int = 0,
) -> str:
    """Render a summary of active filters.
    
    Args:
        source_filter: Active source filter
        time_window: Active time window
        sentiment_filter: Active sentiment filter
        total_results: Number of results
        
    Returns:
        HTML string for the summary
    """
    filters = []
    
    if source_filter and source_filter != "all":
        filters.append(f'<span style="background: #3b82f620; color: #60a5fa; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem;">{source_filter}</span>')
    
    if time_window:
        filters.append(f'<span style="background: #a78bfa20; color: #a78bfa; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem;">{time_window}</span>')
    
    if sentiment_filter and sentiment_filter != "all":
        filters.append(f'<span style="background: #f59e0b20; color: #f59e0b; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem;">{sentiment_filter}</span>')
    
    filters_html = " ".join(filters) if filters else '<span style="color: #64748b;">No filters applied</span>'
    
    return f'''
    <div style="
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 12px 16px;
        background: #0a0f1a;
        border-radius: 8px;
        margin-bottom: 16px;
    ">
        <div style="display: flex; gap: 8px; align-items: center;">
            <span style="color: #64748b; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em;">
                Filters:
            </span>
            {filters_html}
        </div>
        <span style="
            color: #94a3b8;
            font-size: 0.875rem;
        ">{total_results} results</span>
    </div>
    '''



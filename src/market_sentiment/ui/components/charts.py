"""Chart components for the dashboard."""

from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def create_sentiment_gauge(score: float, title: str = "Sentiment Index") -> go.Figure:
    """Create a sentiment gauge chart.
    
    Args:
        score: Sentiment score (-100 to +100)
        title: Chart title
        
    Returns:
        Plotly figure
    """
    # Determine color
    if score >= 30:
        color = "#22c55e"
    elif score <= -30:
        color = "#ef4444"
    else:
        color = "#f59e0b"
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": title, "font": {"size": 16, "color": "#94a3b8"}},
        number={"font": {"size": 48, "color": "#f1f5f9", "family": "JetBrains Mono"}},
        gauge={
            "axis": {
                "range": [-100, 100],
                "tickwidth": 1,
                "tickcolor": "#334155",
                "tickfont": {"color": "#64748b"},
            },
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": "#1e293b",
            "borderwidth": 2,
            "bordercolor": "#334155",
            "steps": [
                {"range": [-100, -30], "color": "rgba(239, 68, 68, 0.2)"},
                {"range": [-30, 30], "color": "rgba(245, 158, 11, 0.2)"},
                {"range": [30, 100], "color": "rgba(34, 197, 94, 0.2)"},
            ],
            "threshold": {
                "line": {"color": "#f1f5f9", "width": 4},
                "thickness": 0.75,
                "value": score,
            },
        },
    ))
    
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#f1f5f9"},
        height=250,
        margin={"l": 30, "r": 30, "t": 50, "b": 30},
    )
    
    return fig


def create_sentiment_history(
    df: pd.DataFrame,
    x_col: str = "timestamp",
    y_col: str = "sentiment_index",
    title: str = "Sentiment History (24h)",
) -> go.Figure:
    """Create a sentiment history line chart with area fill.
    
    Args:
        df: DataFrame with timestamp and sentiment data
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        title: Chart title
        
    Returns:
        Plotly figure
    """
    if df.empty:
        # Return empty chart
        fig = go.Figure()
        fig.add_annotation(
            text="No data available",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font={"size": 16, "color": "#64748b"}
        )
    else:
        # Create the trace
        fig = go.Figure()
        
        # Add area fill
        fig.add_trace(go.Scatter(
            x=df[x_col],
            y=df[y_col],
            fill="tozeroy",
            fillcolor="rgba(59, 130, 246, 0.1)",
            line={"color": "#3b82f6", "width": 2},
            mode="lines",
            name="Sentiment",
        ))
        
        # Add zero line
        fig.add_hline(
            y=0,
            line_dash="dash",
            line_color="#334155",
            annotation_text="Neutral",
            annotation_position="right",
            annotation_font_color="#64748b",
        )
    
    fig.update_layout(
        title={
            "text": title,
            "font": {"size": 16, "color": "#f1f5f9"},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#94a3b8"},
        height=300,
        margin={"l": 50, "r": 30, "t": 50, "b": 50},
        xaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
            "tickfont": {"color": "#64748b"},
        },
        yaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
            "tickfont": {"color": "#64748b"},
            "range": [-100, 100],
        },
        showlegend=False,
    )
    
    return fig


def create_vix_history(
    df: pd.DataFrame,
    x_col: str = "timestamp",
    y_col: str = "vix_level",
    title: str = "VIX History",
) -> go.Figure:
    """Create a VIX history chart with regime bands.
    
    Args:
        df: DataFrame with timestamp and VIX data
        x_col: Column name for x-axis
        y_col: Column name for y-axis
        title: Chart title
        
    Returns:
        Plotly figure
    """
    fig = go.Figure()
    
    # Add regime bands
    fig.add_hrect(y0=0, y1=12, fillcolor="rgba(34, 197, 94, 0.1)", line_width=0)
    fig.add_hrect(y0=12, y1=20, fillcolor="rgba(59, 130, 246, 0.1)", line_width=0)
    fig.add_hrect(y0=20, y1=30, fillcolor="rgba(245, 158, 11, 0.1)", line_width=0)
    fig.add_hrect(y0=30, y1=80, fillcolor="rgba(239, 68, 68, 0.1)", line_width=0)
    
    if not df.empty:
        # Add VIX line
        fig.add_trace(go.Scatter(
            x=df[x_col],
            y=df[y_col],
            line={"color": "#a78bfa", "width": 2},
            mode="lines",
            name="VIX",
        ))
    
    # Add threshold lines
    for level, color, label in [
        (12, "#22c55e", "Low"),
        (20, "#3b82f6", "Normal"),
        (30, "#f59e0b", "Elevated"),
    ]:
        fig.add_hline(
            y=level,
            line_dash="dot",
            line_color=color,
            line_width=1,
        )
    
    fig.update_layout(
        title={
            "text": title,
            "font": {"size": 16, "color": "#f1f5f9"},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#94a3b8"},
        height=250,
        margin={"l": 50, "r": 30, "t": 50, "b": 50},
        xaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
        },
        yaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
            "range": [0, 50],
        },
        showlegend=False,
    )
    
    return fig


def create_source_health_chart(
    source_stats: list[dict[str, Any]],
    title: str = "Source Health (24h)",
) -> go.Figure:
    """Create a source health bar chart.
    
    Args:
        source_stats: List of source statistics
        title: Chart title
        
    Returns:
        Plotly figure
    """
    if not source_stats:
        fig = go.Figure()
        fig.add_annotation(
            text="No data available",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font={"size": 16, "color": "#64748b"}
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=200,
        )
        return fig
    
    sources = [s.get("source", "unknown") for s in source_stats]
    counts = [s.get("signals_24h", 0) for s in source_stats]
    sentiments = [s.get("avg_sentiment", 0) for s in source_stats]
    
    # Color based on sentiment
    colors = [
        "#22c55e" if s > 0.3 else "#ef4444" if s < -0.3 else "#f59e0b"
        for s in sentiments
    ]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=sources,
        y=counts,
        marker_color=colors,
        text=counts,
        textposition="outside",
        textfont={"color": "#f1f5f9"},
    ))
    
    fig.update_layout(
        title={
            "text": title,
            "font": {"size": 16, "color": "#f1f5f9"},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#94a3b8"},
        height=250,
        margin={"l": 50, "r": 30, "t": 50, "b": 80},
        xaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
            "tickangle": -45,
        },
        yaxis={
            "gridcolor": "#1e293b",
            "linecolor": "#334155",
        },
        showlegend=False,
    )
    
    return fig


def create_pipeline_timeline(
    runs: list[dict[str, Any]],
    title: str = "Pipeline Runs (24h)",
) -> go.Figure:
    """Create a pipeline run timeline chart.
    
    Args:
        runs: List of pipeline runs
        title: Chart title
        
    Returns:
        Plotly figure
    """
    fig = go.Figure()
    
    if not runs:
        fig.add_annotation(
            text="No runs recorded",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font={"size": 16, "color": "#64748b"}
        )
    else:
        # Create timeline bars
        for i, run in enumerate(runs[:24]):
            status = run.get("status", "unknown")
            color = "#22c55e" if status == "completed" else "#ef4444"
            
            fig.add_trace(go.Bar(
                x=[1],
                y=[i],
                orientation="h",
                marker_color=color,
                showlegend=False,
                hovertemplate=f"Run {i+1}: {status}<extra></extra>",
            ))
    
    fig.update_layout(
        title={
            "text": title,
            "font": {"size": 16, "color": "#f1f5f9"},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#94a3b8"},
        height=200,
        margin={"l": 50, "r": 30, "t": 50, "b": 30},
        xaxis={"visible": False},
        yaxis={"visible": False},
        showlegend=False,
    )
    
    return fig


def create_success_rate_gauge(rate: float, title: str = "Success Rate") -> go.Figure:
    """Create a success rate gauge chart.
    
    Args:
        rate: Success rate (0-100)
        title: Chart title
        
    Returns:
        Plotly figure
    """
    # Determine color
    if rate >= 90:
        color = "#22c55e"
    elif rate >= 70:
        color = "#f59e0b"
    else:
        color = "#ef4444"
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=rate,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": title, "font": {"size": 14, "color": "#94a3b8"}},
        number={
            "font": {"size": 36, "color": "#f1f5f9", "family": "JetBrains Mono"},
            "suffix": "%",
        },
        gauge={
            "axis": {
                "range": [0, 100],
                "tickwidth": 1,
                "tickcolor": "#334155",
                "tickfont": {"color": "#64748b"},
            },
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": "#1e293b",
            "borderwidth": 2,
            "bordercolor": "#334155",
            "steps": [
                {"range": [0, 70], "color": "rgba(239, 68, 68, 0.2)"},
                {"range": [70, 90], "color": "rgba(245, 158, 11, 0.2)"},
                {"range": [90, 100], "color": "rgba(34, 197, 94, 0.2)"},
            ],
        },
    ))
    
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#f1f5f9"},
        height=200,
        margin={"l": 20, "r": 20, "t": 40, "b": 20},
    )
    
    return fig



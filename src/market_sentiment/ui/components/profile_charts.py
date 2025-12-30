"""Profile comparison charts for multi-profile sentiment analysis."""

from typing import Any
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from market_sentiment.schemas.snapshot import MarketSnapshot, ProfileSentiment


# Color palette for profiles
PROFILE_COLORS = {
    "institutional": "#3B82F6",  # Blue - trustworthy, professional
    "media": "#8B5CF6",          # Purple - news, broadcast
    "retail": "#F59E0B",         # Amber - retail, everyday
    "social": "#10B981",         # Emerald - social, viral
}

PROFILE_LABELS = {
    "institutional": "Institutional",
    "media": "Media",
    "retail": "Retail",
    "social": "Social",
}


def create_profile_comparison_bars(snapshot: MarketSnapshot) -> go.Figure:
    """Create bar chart comparing sentiment across profiles.

    Args:
        snapshot: Market snapshot with profile sentiments

    Returns:
        Plotly figure
    """
    if not snapshot.profile_sentiments:
        return _create_empty_figure("No profile data available")

    profiles = []
    sentiments = []
    colors = []
    
    for ps in snapshot.profile_sentiments:
        profiles.append(PROFILE_LABELS.get(ps.profile, ps.profile.title()))
        sentiments.append(ps.sentiment_index)
        colors.append(PROFILE_COLORS.get(ps.profile, "#94A3B8"))

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=profiles,
        y=sentiments,
        marker_color=colors,
        text=[f"{s:.1f}" for s in sentiments],
        textposition="outside",
        textfont=dict(color="white", size=14, family="JetBrains Mono"),
        hovertemplate="<b>%{x}</b><br>Sentiment: %{y:.1f}<extra></extra>",
    ))

    # Add zero line
    fig.add_hline(y=0, line_dash="dash", line_color="#64748B", line_width=1)

    # Add sentiment regions
    fig.add_hrect(y0=-100, y1=-20, fillcolor="#EF4444", opacity=0.1, line_width=0)
    fig.add_hrect(y0=-20, y1=20, fillcolor="#F59E0B", opacity=0.1, line_width=0)
    fig.add_hrect(y0=20, y1=100, fillcolor="#22C55E", opacity=0.1, line_width=0)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        title=dict(
            text="Sentiment by Participant Profile",
            font=dict(size=18, color="#F8FAFC"),
            x=0.5,
        ),
        xaxis=dict(
            title="",
            tickfont=dict(color="#94A3B8", size=12),
            showgrid=False,
        ),
        yaxis=dict(
            title="Sentiment Index",
            range=[-100, 100],
            tickfont=dict(color="#94A3B8", size=11),
            gridcolor="rgba(148, 163, 184, 0.2)",
            zerolinecolor="#64748B",
        ),
        margin=dict(l=60, r=40, t=60, b=40),
        height=350,
        showlegend=False,
    )

    return fig


def create_profile_gauges(snapshot: MarketSnapshot) -> go.Figure:
    """Create gauge charts for each profile sentiment.

    Args:
        snapshot: Market snapshot with profile sentiments

    Returns:
        Plotly figure with multiple gauges
    """
    if not snapshot.profile_sentiments:
        return _create_empty_figure("No profile data available")

    n_profiles = len(snapshot.profile_sentiments)
    fig = make_subplots(
        rows=1, cols=n_profiles,
        specs=[[{"type": "indicator"}] * n_profiles],
        horizontal_spacing=0.05,
    )

    for i, ps in enumerate(snapshot.profile_sentiments, 1):
        color = PROFILE_COLORS.get(ps.profile, "#94A3B8")
        label = PROFILE_LABELS.get(ps.profile, ps.profile.title())

        fig.add_trace(go.Indicator(
            mode="gauge+number",
            value=ps.sentiment_index,
            title=dict(
                text=f"<b>{label}</b><br><span style='font-size:10px'>({ps.signal_count} signals)</span>",
                font=dict(size=14, color="#F8FAFC"),
            ),
            number=dict(
                font=dict(size=24, color=color, family="JetBrains Mono"),
                suffix="",
            ),
            gauge=dict(
                axis=dict(
                    range=[-100, 100],
                    tickfont=dict(size=10, color="#94A3B8"),
                    tickvals=[-100, -50, 0, 50, 100],
                ),
                bar=dict(color=color, thickness=0.7),
                bgcolor="rgba(30, 41, 59, 0.8)",
                borderwidth=1,
                bordercolor="#334155",
                steps=[
                    dict(range=[-100, -20], color="rgba(239, 68, 68, 0.3)"),
                    dict(range=[-20, 20], color="rgba(245, 158, 11, 0.3)"),
                    dict(range=[20, 100], color="rgba(34, 197, 94, 0.3)"),
                ],
            ),
        ), row=1, col=i)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=30, r=30, t=80, b=20),
        height=280,
    )

    return fig


def create_divergence_gauge(snapshot: MarketSnapshot) -> go.Figure:
    """Create gauge showing institutional vs retail divergence.

    Args:
        snapshot: Market snapshot with divergence data

    Returns:
        Plotly figure
    """
    divergence = snapshot.sentiment_divergence
    
    # Determine color based on divergence
    if abs(divergence) < 20:
        color = "#22C55E"  # Green - aligned
        status = "Aligned"
    elif abs(divergence) < 40:
        color = "#F59E0B"  # Amber - slight
        status = "Slight"
    elif abs(divergence) < 60:
        color = "#F97316"  # Orange - moderate
        status = "Moderate"
    else:
        color = "#EF4444"  # Red - strong
        status = "Strong"

    fig = go.Figure()

    fig.add_trace(go.Indicator(
        mode="gauge+number+delta",
        value=divergence,
        title=dict(
            text=f"<b>Institutional vs Retail Divergence</b><br><span style='font-size:12px;color:{color}'>{status} Divergence</span>",
            font=dict(size=16, color="#F8FAFC"),
        ),
        number=dict(
            font=dict(size=32, color=color, family="JetBrains Mono"),
            suffix="",
        ),
        gauge=dict(
            shape="bullet",
            axis=dict(
                range=[-100, 100],
                tickfont=dict(size=10, color="#94A3B8"),
                tickvals=[-100, -60, -20, 0, 20, 60, 100],
            ),
            bar=dict(color=color, thickness=0.6),
            bgcolor="rgba(30, 41, 59, 0.8)",
            borderwidth=1,
            bordercolor="#334155",
            steps=[
                dict(range=[-100, -60], color="rgba(239, 68, 68, 0.4)"),
                dict(range=[-60, -20], color="rgba(249, 115, 22, 0.3)"),
                dict(range=[-20, 20], color="rgba(34, 197, 94, 0.3)"),
                dict(range=[20, 60], color="rgba(249, 115, 22, 0.3)"),
                dict(range=[60, 100], color="rgba(239, 68, 68, 0.4)"),
            ],
        ),
    ))

    # Add annotations
    fig.add_annotation(
        x=0, y=-0.3,
        text="<b>Retail Bullish</b><br>Institutions Bearish",
        showarrow=False,
        font=dict(size=10, color="#94A3B8"),
        xanchor="left",
    )
    fig.add_annotation(
        x=1, y=-0.3,
        text="<b>Institutions Bullish</b><br>Retail Bearish",
        showarrow=False,
        font=dict(size=10, color="#94A3B8"),
        xanchor="right",
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=40, r=40, t=80, b=80),
        height=200,
    )

    return fig


def create_profile_radar(snapshot: MarketSnapshot) -> go.Figure:
    """Create radar chart showing profile metrics.

    Args:
        snapshot: Market snapshot with profile sentiments

    Returns:
        Plotly figure
    """
    if not snapshot.profile_sentiments:
        return _create_empty_figure("No profile data available")

    categories = []
    values = []
    
    for ps in snapshot.profile_sentiments:
        label = PROFILE_LABELS.get(ps.profile, ps.profile.title())
        categories.append(label)
        # Normalize sentiment to 0-100 scale for radar
        values.append((ps.sentiment_index + 100) / 2)

    # Close the radar
    categories.append(categories[0])
    values.append(values[0])

    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=values,
        theta=categories,
        fill="toself",
        fillcolor="rgba(59, 130, 246, 0.3)",
        line=dict(color="#3B82F6", width=2),
        marker=dict(size=8, color="#3B82F6"),
        name="Sentiment",
    ))

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        polar=dict(
            bgcolor="rgba(30, 41, 59, 0.5)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickfont=dict(size=9, color="#94A3B8"),
                gridcolor="rgba(148, 163, 184, 0.2)",
            ),
            angularaxis=dict(
                tickfont=dict(size=11, color="#F8FAFC"),
                gridcolor="rgba(148, 163, 184, 0.2)",
            ),
        ),
        title=dict(
            text="Sentiment Radar",
            font=dict(size=16, color="#F8FAFC"),
            x=0.5,
        ),
        margin=dict(l=60, r=60, t=60, b=60),
        height=300,
        showlegend=False,
    )

    return fig


def create_profile_drivers_table(snapshot: MarketSnapshot) -> str:
    """Create HTML table showing top drivers by profile.

    Args:
        snapshot: Market snapshot with profile sentiments

    Returns:
        HTML string
    """
    if not snapshot.profile_sentiments:
        return "<p style='color:#94A3B8;text-align:center;'>No profile data available</p>"

    rows = []
    
    for ps in snapshot.profile_sentiments:
        color = PROFILE_COLORS.get(ps.profile, "#94A3B8")
        label = PROFILE_LABELS.get(ps.profile, ps.profile.title())
        
        drivers_html = ""
        for driver in ps.top_drivers[:3]:
            impact_color = "#22C55E" if driver.impact_score > 0 else "#EF4444" if driver.impact_score < 0 else "#F59E0B"
            drivers_html += f"""
                <div style="margin: 4px 0; padding: 6px; background: rgba(30, 41, 59, 0.5); border-radius: 4px;">
                    <span style="color: {impact_color}; font-weight: 600;">{driver.impact_score:+.2f}</span>
                    <span style="color: #E2E8F0; margin-left: 8px;">{driver.driver[:60]}...</span>
                </div>
            """
        
        if not drivers_html:
            drivers_html = "<span style='color:#64748B;font-style:italic;'>No drivers</span>"

        rows.append(f"""
            <tr>
                <td style="padding: 12px; vertical-align: top;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="width: 12px; height: 12px; border-radius: 50%; background: {color};"></span>
                        <span style="color: #F8FAFC; font-weight: 600;">{label}</span>
                    </div>
                    <div style="color: #94A3B8; font-size: 0.85em; margin-top: 4px;">
                        {ps.signal_count} signals | Confidence: {ps.confidence:.0%}
                    </div>
                </td>
                <td style="padding: 12px; text-align: center; vertical-align: top;">
                    <span style="font-size: 1.5em; font-weight: 700; color: {color}; font-family: 'JetBrains Mono', monospace;">
                        {ps.sentiment_index:+.1f}
                    </span>
                    <div style="color: #94A3B8; font-size: 0.8em;">{ps.sentiment_label}</div>
                </td>
                <td style="padding: 12px; vertical-align: top;">{drivers_html}</td>
            </tr>
        """)

    return f"""
        <table style="width: 100%; border-collapse: collapse; background: rgba(15, 23, 42, 0.8); border-radius: 12px; overflow: hidden;">
            <thead>
                <tr style="background: rgba(30, 41, 59, 0.8);">
                    <th style="padding: 12px; text-align: left; color: #94A3B8; font-weight: 600;">Profile</th>
                    <th style="padding: 12px; text-align: center; color: #94A3B8; font-weight: 600;">Sentiment</th>
                    <th style="padding: 12px; text-align: left; color: #94A3B8; font-weight: 600;">Top Drivers</th>
                </tr>
            </thead>
            <tbody>
                {''.join(rows)}
            </tbody>
        </table>
    """


def create_divergence_history(history: list[dict[str, Any]]) -> go.Figure:
    """Create line chart showing divergence over time.

    Args:
        history: List of snapshot history with divergence data

    Returns:
        Plotly figure
    """
    if not history:
        return _create_empty_figure("No historical data available")

    timestamps = []
    divergences = []
    
    for h in history:
        timestamps.append(h.get("timestamp"))
        divergences.append(h.get("sentiment_divergence", 0))

    fig = go.Figure()

    # Add divergence line
    fig.add_trace(go.Scatter(
        x=timestamps,
        y=divergences,
        mode="lines+markers",
        name="Divergence",
        line=dict(color="#3B82F6", width=2),
        marker=dict(size=6, color="#3B82F6"),
        fill="tozeroy",
        fillcolor="rgba(59, 130, 246, 0.2)",
        hovertemplate="<b>%{x}</b><br>Divergence: %{y:.1f}<extra></extra>",
    ))

    # Add threshold lines
    fig.add_hline(y=60, line_dash="dash", line_color="#EF4444", line_width=1,
                  annotation_text="Strong", annotation_position="right")
    fig.add_hline(y=-60, line_dash="dash", line_color="#EF4444", line_width=1)
    fig.add_hline(y=20, line_dash="dot", line_color="#F59E0B", line_width=1,
                  annotation_text="Moderate", annotation_position="right")
    fig.add_hline(y=-20, line_dash="dot", line_color="#F59E0B", line_width=1)
    fig.add_hline(y=0, line_dash="solid", line_color="#64748B", line_width=1)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        title=dict(
            text="Divergence History (24h)",
            font=dict(size=16, color="#F8FAFC"),
            x=0.5,
        ),
        xaxis=dict(
            title="",
            tickfont=dict(color="#94A3B8", size=10),
            gridcolor="rgba(148, 163, 184, 0.2)",
        ),
        yaxis=dict(
            title="Divergence",
            range=[-100, 100],
            tickfont=dict(color="#94A3B8", size=10),
            gridcolor="rgba(148, 163, 184, 0.2)",
            zerolinecolor="#64748B",
        ),
        margin=dict(l=60, r=80, t=60, b=40),
        height=300,
        showlegend=False,
    )

    return fig


def _create_empty_figure(message: str) -> go.Figure:
    """Create an empty figure with a message.

    Args:
        message: Message to display

    Returns:
        Plotly figure
    """
    fig = go.Figure()
    fig.add_annotation(
        x=0.5, y=0.5,
        text=message,
        showarrow=False,
        font=dict(size=14, color="#94A3B8"),
        xref="paper", yref="paper",
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        height=250,
    )
    return fig



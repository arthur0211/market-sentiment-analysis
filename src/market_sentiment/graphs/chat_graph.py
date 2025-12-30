"""LangGraph workflow for chat/Q&A about market sentiment."""

from datetime import datetime, timezone, timedelta
from typing import TypedDict, Annotated, Any, Literal
import operator

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

from market_sentiment.config.settings import get_settings
from market_sentiment.storage.database import Database
from market_sentiment.storage.persistence import PersistenceLayer
from market_sentiment.utils.logging import get_logger

logger = get_logger(__name__)


class ChatState(TypedDict):
    """State for the chat graph."""

    messages: Annotated[list[BaseMessage], operator.add]
    context: dict[str, Any]


# Define tools for the chat agent
def create_chat_tools(database: Database, persistence: PersistenceLayer):
    """Create tools for the chat agent.

    Args:
        database: Database instance
        persistence: Persistence layer

    Returns:
        List of tools
    """

    @tool
    def get_latest_snapshot() -> dict[str, Any]:
        """Get the most recent market sentiment snapshot with current metrics."""
        snapshot = persistence.get_latest_snapshot()
        if snapshot is None:
            return {"error": "No snapshot available"}

        return {
            "snapshot_id": snapshot.snapshot_id,
            "timestamp": snapshot.timestamp.isoformat(),
            "sentiment_index": snapshot.sentiment_index,
            "sentiment_label": snapshot.sentiment_label,
            "sentiment_change_1h": snapshot.sentiment_change_1h,
            "vix_level": snapshot.regime.vix_level,
            "vix_regime": snapshot.regime.vix_regime.value,
            "fear_greed_lite": snapshot.regime.fear_greed_lite,
            "top_themes": [
                {"theme": t.theme, "contribution": t.contribution_score}
                for t in snapshot.top_themes[:5]
            ],
            "top_drivers": [
                {"driver": d.driver, "impact": d.impact_score, "snippets": d.snippets[:2]}
                for d in snapshot.top_drivers[:5]
            ],
            "documents_analyzed": snapshot.documents_analyzed,
            "sources_covered": snapshot.sources_covered,
        }

    @tool
    def get_snapshot_history(hours: int = 24) -> list[dict[str, Any]]:
        """Get sentiment history for the specified number of hours.

        Args:
            hours: Number of hours of history (default 24)
        """
        history = persistence.get_snapshot_history(hours=hours)
        return history

    @tool
    def query_signals(
        source_id: str | None = None,
        hours: int = 1,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Query recent signals with optional source filter.

        Args:
            source_id: Filter by source (e.g., 'sec_edgar', 'fed_press')
            hours: Number of hours to look back
            limit: Maximum signals to return
        """
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        signals = database.get_signals_since(
            since=since,
            valid_only=True,
            limit=limit,
        )

        if source_id:
            signals = [s for s in signals if s.get("source_id") == source_id]

        return [
            {
                "signal_id": s["signal_id"],
                "source_id": s["source_id"],
                "sentiment_label": s["sentiment_label"],
                "sentiment_score": s["sentiment_score"],
                "summary": s.get("summary"),
                "driver_text": s.get("driver_text"),
                "snippet": s.get("snippet"),
            }
            for s in signals[:limit]
        ]

    @tool
    def get_source_health() -> list[dict[str, Any]]:
        """Get health status of all data sources."""
        # Get recent pipeline runs
        runs = database.get_pipeline_runs(limit=24)

        # Get database stats
        stats = database.get_stats()

        return {
            "database_stats": stats,
            "recent_runs": len(runs),
            "last_run": runs[0] if runs else None,
        }

    @tool
    def compare_periods(
        period1_hours_ago: int,
        period2_hours_ago: int,
    ) -> dict[str, Any]:
        """Compare sentiment between two time periods.

        Args:
            period1_hours_ago: Start of first period (hours ago)
            period2_hours_ago: Start of second period (hours ago)
        """
        now = datetime.now(timezone.utc)

        # Get snapshots for both periods
        period1_start = now - timedelta(hours=period1_hours_ago)
        period2_start = now - timedelta(hours=period2_hours_ago)

        history = persistence.get_snapshot_history(hours=max(period1_hours_ago, period2_hours_ago))

        if not history:
            return {"error": "No historical data available"}

        # Find closest snapshots
        def find_closest(target: datetime) -> dict | None:
            closest = None
            min_diff = float("inf")
            for h in history:
                ts = h["timestamp"]
                if isinstance(ts, str):
                    ts = datetime.fromisoformat(ts)
                diff = abs((ts - target).total_seconds())
                if diff < min_diff:
                    min_diff = diff
                    closest = h
            return closest

        snap1 = find_closest(period1_start)
        snap2 = find_closest(period2_start)

        if not snap1 or not snap2:
            return {"error": "Could not find snapshots for comparison"}

        return {
            "period1": {
                "hours_ago": period1_hours_ago,
                "sentiment_index": snap1.get("sentiment_index"),
                "vix_level": snap1.get("vix_level"),
            },
            "period2": {
                "hours_ago": period2_hours_ago,
                "sentiment_index": snap2.get("sentiment_index"),
                "vix_level": snap2.get("vix_level"),
            },
            "change": {
                "sentiment_index": (snap1.get("sentiment_index", 0) or 0) - (snap2.get("sentiment_index", 0) or 0),
                "vix_level": (snap1.get("vix_level", 0) or 0) - (snap2.get("vix_level", 0) or 0),
            },
        }

    @tool
    def get_sentiment_by_profile(profile: str) -> dict[str, Any]:
        """Get sentiment filtered by participant profile.

        Args:
            profile: Profile name - one of: institutional, media, retail, social
        """
        snapshot = persistence.get_latest_snapshot()
        if snapshot is None:
            return {"error": "No snapshot available"}

        profile_lower = profile.lower()
        
        for ps in snapshot.profile_sentiments:
            if ps.profile == profile_lower:
                return {
                    "profile": ps.profile,
                    "sentiment_index": ps.sentiment_index,
                    "sentiment_label": ps.sentiment_label,
                    "document_count": ps.document_count,
                    "signal_count": ps.signal_count,
                    "confidence": ps.confidence,
                    "top_drivers": [
                        {"driver": d.driver, "impact": d.impact_score, "snippets": d.snippets[:2]}
                        for d in ps.top_drivers[:5]
                    ],
                }

        available_profiles = [ps.profile for ps in snapshot.profile_sentiments]
        return {
            "error": f"Profile '{profile}' not found. Available profiles: {available_profiles}"
        }

    @tool
    def compare_profiles(profile1: str, profile2: str) -> dict[str, Any]:
        """Compare sentiment between two participant profiles.

        Args:
            profile1: First profile name (e.g., 'institutional')
            profile2: Second profile name (e.g., 'retail')
        """
        snapshot = persistence.get_latest_snapshot()
        if snapshot is None:
            return {"error": "No snapshot available"}

        p1_data = None
        p2_data = None

        for ps in snapshot.profile_sentiments:
            if ps.profile == profile1.lower():
                p1_data = {
                    "profile": ps.profile,
                    "sentiment_index": ps.sentiment_index,
                    "sentiment_label": ps.sentiment_label,
                    "signal_count": ps.signal_count,
                }
            elif ps.profile == profile2.lower():
                p2_data = {
                    "profile": ps.profile,
                    "sentiment_index": ps.sentiment_index,
                    "sentiment_label": ps.sentiment_label,
                    "signal_count": ps.signal_count,
                }

        if not p1_data:
            return {"error": f"Profile '{profile1}' not found"}
        if not p2_data:
            return {"error": f"Profile '{profile2}' not found"}

        divergence = p1_data["sentiment_index"] - p2_data["sentiment_index"]

        # Determine interpretation
        if abs(divergence) < 20:
            interpretation = "Aligned - Both groups have similar sentiment"
        elif divergence > 60:
            interpretation = f"Strong divergence - {profile1.title()} more bullish than {profile2.title()} (potential contrarian opportunity)"
        elif divergence > 20:
            interpretation = f"Moderate divergence - {profile1.title()} more optimistic than {profile2.title()}"
        elif divergence < -60:
            interpretation = f"Strong divergence - {profile2.title()} more bullish than {profile1.title()} (potential contrarian opportunity)"
        else:
            interpretation = f"Moderate divergence - {profile2.title()} more optimistic than {profile1.title()}"

        return {
            profile1.lower(): p1_data,
            profile2.lower(): p2_data,
            "divergence": divergence,
            "interpretation": interpretation,
        }

    @tool
    def get_divergence_alert() -> dict[str, Any]:
        """Check if there is significant divergence between institutional and retail sentiment.
        
        Returns alert status and interpretation if divergence is notable.
        """
        snapshot = persistence.get_latest_snapshot()
        if snapshot is None:
            return {"error": "No snapshot available"}

        divergence = snapshot.sentiment_divergence

        # Determine alert level
        if abs(divergence) < 20:
            alert_level = "none"
            alert_color = "green"
            message = "No significant divergence. Institutional and retail sentiment are aligned."
        elif abs(divergence) < 40:
            alert_level = "low"
            alert_color = "yellow"
            if divergence > 0:
                message = "Slight divergence: Institutions are somewhat more bullish than retail."
            else:
                message = "Slight divergence: Retail is somewhat more bullish than institutions."
        elif abs(divergence) < 60:
            alert_level = "moderate"
            alert_color = "orange"
            if divergence > 0:
                message = "Moderate divergence: Institutions significantly more bullish. This could indicate retail underconfidence."
            else:
                message = "Moderate divergence: Retail significantly more bullish. This could indicate excessive retail optimism."
        else:
            alert_level = "high"
            alert_color = "red"
            if divergence > 0:
                message = "HIGH ALERT: Strong institutional bullishness vs retail bearishness. Historically, this pattern can precede market bottoms."
            else:
                message = "HIGH ALERT: Strong retail bullishness vs institutional bearishness. Historically, this pattern can precede market tops."

        return {
            "divergence": divergence,
            "alert_level": alert_level,
            "alert_color": alert_color,
            "message": message,
            "institutional_sentiment": next(
                (ps.sentiment_index for ps in snapshot.profile_sentiments if ps.profile == "institutional"),
                None
            ),
            "retail_sentiment": next(
                (ps.sentiment_index for ps in snapshot.profile_sentiments if ps.profile == "retail"),
                None
            ),
        }

    @tool
    def get_all_profiles_summary() -> dict[str, Any]:
        """Get a summary of sentiment across all participant profiles."""
        snapshot = persistence.get_latest_snapshot()
        if snapshot is None:
            return {"error": "No snapshot available"}

        profiles = []
        for ps in snapshot.profile_sentiments:
            profiles.append({
                "profile": ps.profile,
                "sentiment_index": ps.sentiment_index,
                "sentiment_label": ps.sentiment_label,
                "signal_count": ps.signal_count,
                "confidence": ps.confidence,
            })

        return {
            "timestamp": snapshot.timestamp.isoformat(),
            "overall_sentiment": snapshot.sentiment_index,
            "overall_label": snapshot.sentiment_label,
            "divergence": snapshot.sentiment_divergence,
            "profiles": profiles,
        }

    return [
        get_latest_snapshot,
        get_snapshot_history,
        query_signals,
        get_source_health,
        compare_periods,
        get_sentiment_by_profile,
        compare_profiles,
        get_divergence_alert,
        get_all_profiles_summary,
    ]


SYSTEM_PROMPT = """You are a market sentiment analyst assistant. You help users understand:
- Current market sentiment and what's driving it
- Recent changes in sentiment and key events
- VIX volatility regime and fear/greed indicators
- Specific signals from SEC filings, Fed communications, news, Reddit, and Twitter
- Sentiment by participant profile (institutional, media, retail, social)
- Divergence between institutional and retail sentiment (contrarian signals)

Available profiles:
- **Institutional**: SEC filings, Fed communications, BLS/BEA releases (highest weight)
- **Media**: News from Yahoo Finance, MarketWatch, CNBC
- **Retail**: Reddit forums (WallStreetBets, r/stocks)
- **Social**: Twitter/X financial accounts

When answering:
1. Always cite specific evidence (snippets) when discussing drivers
2. Be concise but comprehensive
3. Use the tools to get real-time data
4. Explain what the data means in practical terms
5. Highlight divergence between institutional and retail when relevant (can indicate contrarian opportunities)

You have access to tools to query the market sentiment database and analyze sentiment by participant profile."""


def create_chat_graph(
    database: Database | None = None,
    persistence: PersistenceLayer | None = None,
) -> StateGraph:
    """Create the chat graph for Q&A.

    Args:
        database: Database instance
        persistence: Persistence layer

    Returns:
        Compiled StateGraph
    """
    db = database or Database()
    pers = persistence or PersistenceLayer(database=db)

    settings = get_settings()

    # Create LLM
    llm = ChatOpenAI(
        model=settings.llm_model,
        temperature=0.3,
        api_key=settings.openai_api_key,
    )

    # Create tools
    tools = create_chat_tools(db, pers)
    llm_with_tools = llm.bind_tools(tools)

    # Define nodes
    def agent(state: ChatState) -> dict[str, Any]:
        """Run the agent to generate response or tool calls."""
        messages = state["messages"]

        # Add system message if not present
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def should_continue(state: ChatState) -> Literal["tools", "end"]:
        """Determine if we should continue to tools or end."""
        messages = state["messages"]
        last_message = messages[-1]

        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return "end"

    # Build graph
    workflow = StateGraph(ChatState)

    # Add nodes
    workflow.add_node("agent", agent)
    workflow.add_node("tools", ToolNode(tools))

    # Set entry point
    workflow.set_entry_point("agent")

    # Add conditional edges
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "end": END,
        },
    )

    # Tools always go back to agent
    workflow.add_edge("tools", "agent")

    # Compile with memory
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)


async def chat(
    message: str,
    thread_id: str = "default",
    database: Database | None = None,
) -> str:
    """Send a message and get a response.

    Args:
        message: User message
        thread_id: Conversation thread ID
        database: Database instance

    Returns:
        Assistant response
    """
    graph = create_chat_graph(database=database)

    config = {"configurable": {"thread_id": thread_id}}

    state = {
        "messages": [HumanMessage(content=message)],
        "context": {},
    }

    result = await graph.ainvoke(state, config)

    # Get the last AI message
    for msg in reversed(result["messages"]):
        if isinstance(msg, AIMessage):
            return msg.content

    return "I couldn't generate a response."


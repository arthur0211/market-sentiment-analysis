"""LangGraph workflow for market sentiment ingestion pipeline."""

from datetime import datetime, timezone, timedelta
from typing import TypedDict, Annotated, Any
import operator

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from market_sentiment.schemas.document_signal import DocumentSignal, ExtractedSignal
from market_sentiment.schemas.snapshot import MarketSnapshot, RegimeData
from market_sentiment.agents.sources.sec_agent import SECAgent
from market_sentiment.agents.sources.fed_agent import FedAgent
from market_sentiment.agents.sources.bls_agent import BLSAgent
from market_sentiment.agents.sources.bea_agent import BEAAgent
from market_sentiment.agents.sources.vix_agent import VIXAgent
from market_sentiment.agents.sources.news_agent import NewsAgent
from market_sentiment.agents.sources.reddit_agent import RedditAgent
from market_sentiment.agents.sources.twitter_agent import TwitterAgent
from market_sentiment.agents.normalizer import NormalizerAgent
from market_sentiment.agents.extractor import ExtractorAgent
from market_sentiment.agents.quality_gate import QualityGateAgent
from market_sentiment.agents.aggregator import AggregatorAgent
from market_sentiment.agents.publisher import PublisherAgent
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import get_logger
from market_sentiment.utils.metrics import MetricsCollector

logger = get_logger(__name__)


class PipelineState(TypedDict):
    """State for the ingestion pipeline."""

    # Input
    since_timestamp: datetime
    run_id: str

    # Documents from sources
    documents: Annotated[list[DocumentSignal], operator.add]

    # Processing results
    normalized_documents: list[DocumentSignal]
    signals: list[ExtractedSignal]
    valid_signals: list[ExtractedSignal]

    # VIX regime
    regime: RegimeData | None

    # Output
    snapshot: MarketSnapshot | None

    # Errors
    errors: Annotated[list[str], operator.add]


def create_ingestion_graph(
    database: Database | None = None,
    metrics: MetricsCollector | None = None,
    enable_persistence: bool = True,
) -> StateGraph:
    """Create the ingestion pipeline graph.

    Args:
        database: Database instance
        metrics: Metrics collector
        enable_persistence: Whether to enable checkpointing

    Returns:
        Compiled StateGraph
    """
    # Initialize agents
    db = database or Database()
    
    # Institutional sources
    sec_agent = SECAgent(metrics=metrics)
    fed_agent = FedAgent(metrics=metrics)
    bls_agent = BLSAgent(metrics=metrics)
    bea_agent = BEAAgent(metrics=metrics)
    
    # Market data
    vix_agent = VIXAgent(database=db, metrics=metrics)
    
    # Media sources
    news_agent = NewsAgent(metrics=metrics)
    
    # Retail sources
    reddit_agent = RedditAgent(metrics=metrics)
    
    # Social sources
    twitter_agent = TwitterAgent(metrics=metrics)
    
    # Processing agents
    normalizer = NormalizerAgent()
    extractor = ExtractorAgent()
    quality_gate = QualityGateAgent()
    aggregator = AggregatorAgent()
    publisher = PublisherAgent(database=db)

    # Define node functions
    async def fetch_sec(state: PipelineState) -> dict[str, Any]:
        """Fetch SEC filings."""
        try:
            docs = await sec_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("sec_fetch_error", error=str(e))
            return {"errors": [f"SEC: {e}"]}

    async def fetch_fed(state: PipelineState) -> dict[str, Any]:
        """Fetch Fed communications."""
        try:
            docs = await fed_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("fed_fetch_error", error=str(e))
            return {"errors": [f"Fed: {e}"]}

    async def fetch_bls(state: PipelineState) -> dict[str, Any]:
        """Fetch BLS releases."""
        try:
            docs = await bls_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("bls_fetch_error", error=str(e))
            return {"errors": [f"BLS: {e}"]}

    async def fetch_bea(state: PipelineState) -> dict[str, Any]:
        """Fetch BEA releases."""
        try:
            docs = await bea_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("bea_fetch_error", error=str(e))
            return {"errors": [f"BEA: {e}"]}

    async def fetch_vix(state: PipelineState) -> dict[str, Any]:
        """Fetch VIX data and compute regime."""
        try:
            await vix_agent.fetch(state["since_timestamp"])
            regime = vix_agent.get_current_regime()
            return {"regime": regime}
        except Exception as e:
            logger.error("vix_fetch_error", error=str(e))
            return {"errors": [f"VIX: {e}"]}

    async def fetch_news(state: PipelineState) -> dict[str, Any]:
        """Fetch news from media sources."""
        try:
            docs = await news_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("news_fetch_error", error=str(e))
            return {"errors": [f"News: {e}"]}

    async def fetch_reddit(state: PipelineState) -> dict[str, Any]:
        """Fetch Reddit posts from retail forums."""
        try:
            docs = await reddit_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("reddit_fetch_error", error=str(e))
            return {"errors": [f"Reddit: {e}"]}

    async def fetch_twitter(state: PipelineState) -> dict[str, Any]:
        """Fetch Twitter posts via Nitter."""
        try:
            docs = await twitter_agent.fetch(state["since_timestamp"])
            return {"documents": docs}
        except Exception as e:
            logger.error("twitter_fetch_error", error=str(e))
            return {"errors": [f"Twitter: {e}"]}

    def normalize_documents(state: PipelineState) -> dict[str, Any]:
        """Normalize all fetched documents."""
        documents = state.get("documents", [])
        if not documents:
            return {"normalized_documents": []}

        # Get existing hashes for dedup
        existing_hashes: set[str] = set()
        try:
            existing_hashes = db.get_dedup_hashes(
                source_id="all",
                since=state["since_timestamp"] - timedelta(days=1),
            )
        except Exception:
            pass

        normalized = normalizer.normalize_batch(documents, existing_hashes)
        
        # Save documents to database
        for doc in normalized:
            try:
                db.insert_document(
                    doc_id=doc.doc_id,
                    source_id=doc.source_id,
                    published_at=doc.published_at,
                    title=doc.title,
                    raw_content=doc.raw_content,
                    url=doc.url,
                    normalized_content=doc.normalized_content,
                    dedup_hash=doc.quality.dedup_key if doc.quality else None,
                )
            except Exception as e:
                logger.warning("document_save_failed", doc_id=doc.doc_id, error=str(e))
        
        return {"normalized_documents": normalized}

    async def extract_signals(state: PipelineState) -> dict[str, Any]:
        """Extract structured signals from documents."""
        documents = state.get("normalized_documents", [])
        if not documents:
            return {"signals": []}

        signals = await extractor.extract_batch(documents)
        return {"signals": signals}

    def validate_signals(state: PipelineState) -> dict[str, Any]:
        """Validate signals through quality gate."""
        signals = state.get("signals", [])
        if not signals:
            return {"valid_signals": []}

        valid, invalid = quality_gate.validate_batch(signals)

        if invalid:
            logger.warning(
                "signals_rejected",
                count=len(invalid),
                reasons=[s.rejection_reason for s in invalid[:5]],
            )

        return {"valid_signals": valid}

    def aggregate_signals(state: PipelineState) -> dict[str, Any]:
        """Aggregate signals into snapshot."""
        valid_signals = state.get("valid_signals", [])
        regime = state.get("regime")

        # Get previous snapshot for change calculation
        previous = publisher.get_latest_snapshot()

        snapshot = aggregator.aggregate(
            signals=valid_signals,
            regime=regime,
            previous_snapshot=previous,
        )

        return {"snapshot": snapshot}

    def publish_snapshot(state: PipelineState) -> dict[str, Any]:
        """Publish snapshot and persist data."""
        snapshot = state.get("snapshot")
        valid_signals = state.get("valid_signals", [])

        if snapshot is None:
            return {"errors": ["No snapshot to publish"]}

        try:
            result = publisher.publish(snapshot, signals=valid_signals)
            if not result["published"]:
                return {"errors": [f"Publish failed: {result.get('error')}"]}
        except Exception as e:
            return {"errors": [f"Publish error: {e}"]}

        return {}

    # Build the graph
    workflow = StateGraph(PipelineState)

    # Add nodes
    # Institutional sources
    workflow.add_node("fetch_sec", fetch_sec)
    workflow.add_node("fetch_fed", fetch_fed)
    workflow.add_node("fetch_bls", fetch_bls)
    workflow.add_node("fetch_bea", fetch_bea)
    workflow.add_node("fetch_vix", fetch_vix)
    # Media sources
    workflow.add_node("fetch_news", fetch_news)
    # Retail sources
    workflow.add_node("fetch_reddit", fetch_reddit)
    # Social sources
    workflow.add_node("fetch_twitter", fetch_twitter)
    # Processing
    workflow.add_node("normalize", normalize_documents)
    workflow.add_node("extract", extract_signals)
    workflow.add_node("validate", validate_signals)
    workflow.add_node("aggregate", aggregate_signals)
    workflow.add_node("publish", publish_snapshot)

    # Set entry point - start with all fetch nodes in parallel
    workflow.set_entry_point("fetch_sec")

    # Define edges - sequential fetching by category
    # Institutional sources
    workflow.add_edge("fetch_sec", "fetch_fed")
    workflow.add_edge("fetch_fed", "fetch_bls")
    workflow.add_edge("fetch_bls", "fetch_bea")
    workflow.add_edge("fetch_bea", "fetch_vix")
    # Media sources
    workflow.add_edge("fetch_vix", "fetch_news")
    # Retail sources
    workflow.add_edge("fetch_news", "fetch_reddit")
    # Social sources
    workflow.add_edge("fetch_reddit", "fetch_twitter")
    # All fetching complete, start processing
    workflow.add_edge("fetch_twitter", "normalize")

    # Sequential processing
    workflow.add_edge("normalize", "extract")
    workflow.add_edge("extract", "validate")
    workflow.add_edge("validate", "aggregate")
    workflow.add_edge("aggregate", "publish")
    workflow.add_edge("publish", END)

    # Compile with optional persistence
    if enable_persistence:
        memory = MemorySaver()
        return workflow.compile(checkpointer=memory)

    return workflow.compile()


async def run_pipeline(
    since: datetime | None = None,
    database: Database | None = None,
) -> PipelineState:
    """Run the ingestion pipeline.

    Args:
        since: Fetch documents since this timestamp
        database: Database instance

    Returns:
        Final pipeline state
    """
    import uuid

    since = since or (datetime.now(timezone.utc) - timedelta(hours=1))
    run_id = f"run-{uuid.uuid4().hex[:8]}"

    logger.info(
        "pipeline_starting",
        run_id=run_id,
        since=since.isoformat(),
    )

    graph = create_ingestion_graph(database=database)

    initial_state: PipelineState = {
        "since_timestamp": since,
        "run_id": run_id,
        "documents": [],
        "normalized_documents": [],
        "signals": [],
        "valid_signals": [],
        "regime": None,
        "snapshot": None,
        "errors": [],
    }

    # Run the graph
    config = {"configurable": {"thread_id": run_id}}
    final_state = await graph.ainvoke(initial_state, config)

    logger.info(
        "pipeline_completed",
        run_id=run_id,
        documents=len(final_state.get("documents", [])),
        signals=len(final_state.get("valid_signals", [])),
        errors=len(final_state.get("errors", [])),
    )

    return final_state


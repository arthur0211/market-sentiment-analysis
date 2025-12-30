"""CLI entry points for the Market Sentiment Analysis application."""

import asyncio
from datetime import datetime, timezone

from market_sentiment.config.settings import get_settings
from market_sentiment.utils.logging import setup_logging, get_logger


def run_pipeline() -> None:
    """Run the ingestion pipeline once."""
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()
    settings.ensure_directories()

    logger.info(
        "pipeline_starting",
        timestamp=datetime.now(timezone.utc).isoformat(),
        database_path=str(settings.database_path),
    )

    from market_sentiment.graphs.ingestion_graph import create_ingestion_graph

    graph = create_ingestion_graph()

    # Run the pipeline
    asyncio.run(_run_pipeline_async(graph))

    logger.info("pipeline_completed")


async def _run_pipeline_async(graph: object) -> None:
    """Run pipeline asynchronously.

    Args:
        graph: The compiled LangGraph workflow
    """
    from datetime import timedelta

    initial_state = {
        "since_timestamp": datetime.now(timezone.utc) - timedelta(hours=1),
        "documents": [],
        "signals": [],
        "snapshot": None,
        "errors": [],
    }

    # Execute graph with thread config
    import uuid
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = await graph.ainvoke(initial_state, config=config)  # type: ignore
    return result


def run_dashboard() -> None:
    """Launch the Gradio dashboard."""
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()
    settings.ensure_directories()

    logger.info("dashboard_starting")

    from market_sentiment.ui.dashboard import create_dashboard

    demo = create_dashboard()
    demo.launch(share=False)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "dashboard":
        run_dashboard()
    else:
        run_pipeline()


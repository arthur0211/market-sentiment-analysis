# Market Sentiment Analysis (US) — MVP

Real-time market sentiment analysis system with LangGraph multi-agent orchestration, Gradio dashboard, and chat interface.

## Overview

This system ingests public data sources from the US market (SEC filings, Fed communications, macro releases, VIX), extracts structured sentiment signals using LLMs, and presents aggregated insights through:

1. **Gradio Dashboard** — Real-time monitoring of sentiment, themes, and drivers
2. **Chat Interface** — Natural language Q&A about market conditions

## Features

- **Hourly Pipeline Execution** — Automatic ingestion every 60 minutes
- **Multi-Source Ingestion** — SEC EDGAR, Federal Reserve, BLS, BEA, CBOE VIX
- **LLM-Powered Extraction** — Structured sentiment analysis with evidence snippets
- **Evidence-First Design** — All drivers require source snippets (audit trail)
- **Quality Gate** — Validation ensures data integrity
- **Persistent Storage** — DuckDB + Parquet for historical analysis

## Quick Start

### Prerequisites

- Python 3.11+
- OpenAI API key (for LLM extraction)

### Installation

```bash
# Clone and navigate
cd market-sentiment-analysis

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -e ".[dev]"

# Configure environment
copy env.example .env
# Edit .env with your OpenAI API key and email for SEC User-Agent
```

### Configuration

Edit `.env` with your settings:

```ini
OPENAI_API_KEY=sk-your-key-here
SEC_USER_AGENT=MarketSentimentAnalysis/1.0 (your-email@example.com)
```

### Running

#### Run Pipeline Once

```bash
python scripts/run_pipeline.py
```

#### Start Dashboard

```bash
python -c "from market_sentiment.ui.dashboard import launch_dashboard; launch_dashboard()"
```

#### Start Scheduler (Hourly)

```bash
python scripts/scheduler.py
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Data Sources                                  │
├─────────┬─────────┬─────────┬─────────┬─────────┬─────────────────────┤
│   SEC   │   Fed   │   BLS   │   BEA   │   VIX   │  Reddit (optional) │
│  EDGAR  │  Press  │ Releases│ Releases│  Cboe   │                    │
└────┬────┴────┬────┴────┬────┴────┬────┴────┬────┴────────────────────┘
     │         │         │         │         │
     └─────────┴─────────┴────┬────┴─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Coordinator      │
                    │  Agent            │
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Normalizer       │
                    │  (HTML clean,     │
                    │   dedup, UTC)     │
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Extractor        │
                    │  (LLM structured  │
                    │   output)         │
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Quality Gate     │
                    │  (snippet required│
                    │   validation)     │
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Aggregator       │
                    │  (sentiment index,│
                    │   themes, drivers)│
                    └─────────┬─────────┘
                              │
                    ┌─────────▼─────────┐
                    │  Publisher        │
                    │  (DuckDB, Parquet)│
                    └─────────┬─────────┘
                              │
              ┌───────────────┴───────────────┐
              │                               │
     ┌────────▼────────┐             ┌────────▼────────┐
     │ Gradio Dashboard│             │ Chat Interface  │
     │ (Overview,      │             │ (Q&A, evidence  │
     │  Drill-down,    │             │  exploration)   │
     │  Health)        │             │                 │
     └─────────────────┘             └─────────────────┘
```

## Project Structure

```
market-sentiment-analysis/
├── src/market_sentiment/
│   ├── agents/           # Processing agents
│   │   ├── sources/      # Source-specific agents (SEC, Fed, etc.)
│   │   ├── normalizer.py
│   │   ├── extractor.py
│   │   ├── quality_gate.py
│   │   ├── aggregator.py
│   │   └── publisher.py
│   ├── config/           # Settings and source registry
│   ├── graphs/           # LangGraph workflows
│   ├── schemas/          # Pydantic data models
│   ├── storage/          # DuckDB and persistence
│   ├── ui/               # Gradio dashboard
│   └── utils/            # Logging and metrics
├── scripts/              # CLI entry points
├── tests/                # Pytest test suite
├── data/                 # Generated data (DuckDB, Parquet)
└── pyproject.toml        # Dependencies
```

## Data Sources

| Source | Type | Update Frequency | Signal Type |
|--------|------|------------------|-------------|
| SEC EDGAR | RSS (8-K filings) | 10 min | Primary |
| Federal Reserve | RSS (press, speeches) | 1 hour | Policy |
| BLS | RSS (CPI, employment) | 1 hour | Macro |
| BEA | RSS (GDP, PCE) | 1 hour | Macro |
| CBOE VIX | CSV | Daily | Regime |
| Reddit | RSS | 15 min | Narrative (optional) |

## Key Concepts

### Sentiment Index

Weighted average of signal sentiments, scaled to -100 (very bearish) to +100 (very bullish).

Weights consider:
- Source reliability
- Signal type importance
- Time decay (half-life)
- Confidence scores

### Evidence Requirement

**Every driver must include a snippet** — direct quote or close paraphrase from the source document. Drivers without evidence are rejected by the Quality Gate.

### VIX Regime

| Level | Classification |
|-------|---------------|
| < 12 | Low (complacency) |
| 12-20 | Normal |
| 20-30 | Elevated |
| > 30 | Extreme (fear) |

## API / Programmatic Usage

```python
from market_sentiment.graphs.ingestion_graph import run_pipeline
from market_sentiment.graphs.chat_graph import chat
from datetime import datetime, timezone, timedelta
import asyncio

# Run pipeline
async def main():
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    result = await run_pipeline(since=since)
    
    snapshot = result["snapshot"]
    print(f"Sentiment: {snapshot.sentiment_index}")
    print(f"Top Theme: {snapshot.top_themes[0].theme}")

# Chat query
async def ask():
    response = await chat("What's driving market sentiment today?")
    print(response)

asyncio.run(main())
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=market_sentiment --cov-report=html

# Run specific test file
pytest tests/test_schemas.py -v
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Format code
ruff format src tests

# Lint
ruff check src tests

# Type check
mypy src
```

## Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | OpenAI API key |
| `LLM_MODEL` | gpt-4o-mini | Model for extraction |
| `SEC_USER_AGENT` | - | Required: email for SEC compliance |
| `DATABASE_PATH` | data/market_sentiment.duckdb | Database location |
| `PIPELINE_INTERVAL_MINUTES` | 60 | Run frequency |
| `LOG_LEVEL` | INFO | Logging verbosity |
| `LOG_FORMAT` | json | Log format (json/console) |

## License

MIT

## References

- [Alpha Pulse](https://github.com/andersonvc/alpha-pulse) — SEC 8-K parsing patterns
- [LangGraph](https://langchain-ai.github.io/langgraph/) — Multi-agent orchestration
- [Gradio](https://gradio.app/) — Dashboard framework
- [SEC EDGAR](https://www.sec.gov/structureddata/rss-feeds) — Structured disclosure feeds



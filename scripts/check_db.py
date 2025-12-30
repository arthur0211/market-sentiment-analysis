#!/usr/bin/env python3
"""Script to check database contents."""

import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from market_sentiment.storage.database import Database


def main():
    db = Database()

    # Stats gerais
    stats = db.get_stats()
    print("=== Database Stats ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")

    # Ultimo snapshot
    print("\n=== Latest Snapshot ===")
    snap = db.get_latest_snapshot()
    if snap:
        print(f"  snapshot_id: {snap.get('snapshot_id')}")
        print(f"  timestamp: {snap.get('timestamp')}")
        print(f"  sentiment_index: {snap.get('sentiment_index')}")
        print(f"  vix_level: {snap.get('vix_level')}")
        print(f"  vix_regime: {snap.get('vix_regime')}")
        print(f"  fear_greed_lite: {snap.get('fear_greed_lite')}")
        print(f"  documents_analyzed: {snap.get('documents_analyzed')}")
        print(f"  signals_extracted: {snap.get('signals_extracted')}")
    else:
        print("  No snapshot")

    # Ultimos documentos
    print("\n=== Recent Documents (last 7 days) ===")
    since = datetime.now(timezone.utc) - timedelta(days=7)
    docs = db.get_documents_since(since, limit=10)
    if docs:
        for d in docs:
            title = d.get("title", "No title")
            if len(title) > 60:
                title = title[:60] + "..."
            print(f"  [{d.get('source_id', 'unknown')}] {title}")
    else:
        print("  No documents found")

    # Ultimos signals
    print("\n=== Recent Signals (last 7 days) ===")
    signals = db.get_signals_since(since, valid_only=True, limit=10)
    if signals:
        for s in signals:
            summary = s.get("summary", "")
            if summary and len(summary) > 40:
                summary = summary[:40] + "..."
            print(
                f"  [{s.get('source_id')}] {s.get('sentiment_label')} "
                f"({s.get('sentiment_score', 0):.2f}) - {summary or 'No summary'}"
            )
    else:
        print("  No signals found")

    # VIX data
    print("\n=== VIX Latest ===")
    vix = db.get_latest_vix()
    if vix:
        print(f"  Date: {vix.get('date')}")
        print(f"  Open: {vix.get('open_price')}")
        print(f"  High: {vix.get('high_price')}")
        print(f"  Low: {vix.get('low_price')}")
        print(f"  Close: {vix.get('close_price')}")
    else:
        print("  No VIX data")

    # Pipeline runs
    print("\n=== Pipeline Runs (last 24h) ===")
    runs = db.get_pipeline_runs(limit=10)
    if runs:
        for r in runs:
            print(
                f"  [{r.get('status')}] {r.get('started_at')} - "
                f"docs: {r.get('documents_processed')}, signals: {r.get('signals_extracted')}"
            )
    else:
        print("  No pipeline runs")


if __name__ == "__main__":
    main()



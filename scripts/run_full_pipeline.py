#!/usr/bin/env python3
"""Script to run full pipeline with 24h window and verify results."""

import asyncio
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from market_sentiment.graphs.ingestion_graph import run_pipeline
from market_sentiment.storage.database import Database
from market_sentiment.utils.logging import setup_logging

setup_logging()


async def main():
    print("=" * 60)
    print("RUNNING FULL PIPELINE (24h window)")
    print("=" * 60)
    
    db = Database()
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    
    print(f"\nFetching documents since: {since.isoformat()}")
    
    result = await run_pipeline(since=since, database=db)
    
    print("\n" + "=" * 60)
    print("PIPELINE RESULTS")
    print("=" * 60)
    
    print(f"  Documents fetched: {len(result.get('documents', []))}")
    print(f"  Documents normalized: {len(result.get('normalized_documents', []))}")
    print(f"  Signals extracted: {len(result.get('signals', []))}")
    print(f"  Valid signals: {len(result.get('valid_signals', []))}")
    snapshot = result.get("snapshot")
    print(f"  Snapshot: {snapshot.snapshot_id if snapshot else 'None'}")
    print(f"  Errors: {len(result.get('errors', []))}")
    
    if result.get('errors'):
        print("\n--- Errors ---")
        for e in result['errors'][:5]:
            print(f"  - {e}")
    
    if snapshot:
        print("\n--- Snapshot Details ---")
        print(f"  Sentiment Index: {snapshot.sentiment_index:.2f}")
        print(f"  Sentiment Label: {snapshot.sentiment_label}")
        print(f"  VIX Level: {snapshot.regime.vix_level:.2f}")
        print(f"  VIX Regime: {snapshot.regime.vix_regime.value}")
        print(f"  Fear/Greed: {snapshot.regime.fear_greed_lite:.2f}")
        print(f"  Top Themes: {len(snapshot.top_themes)}")
        print(f"  Top Drivers: {len(snapshot.top_drivers)}")
        
        if snapshot.top_drivers:
            print("\n--- Top Drivers ---")
            for d in snapshot.top_drivers[:5]:
                driver_text = d.driver[:70] + "..." if len(d.driver) > 70 else d.driver
                print(f"    [{d.impact_score:+.2f}] {driver_text}")
                if d.snippets:
                    snippet = d.snippets[0][:80] + "..." if len(d.snippets[0]) > 80 else d.snippets[0]
                    print(f"          Evidence: {snippet}")
        
        if snapshot.top_themes:
            print("\n--- Top Themes ---")
            for t in snapshot.top_themes[:5]:
                print(f"    [{t.contribution_score:+.2f}] {t.theme} ({t.driver_count} drivers, {t.source_count} sources)")
    
    # Check database
    print("\n" + "=" * 60)
    print("DATABASE VERIFICATION")
    print("=" * 60)
    stats = db.get_stats()
    print(f"  Documents in DB: {stats.get('documents_count', 0)}")
    print(f"  Signals in DB: {stats.get('signals_count', 0)}")
    print(f"  Drivers in DB: {stats.get('drivers_count', 0)}")
    print(f"  Snapshots in DB: {stats.get('snapshots_count', 0)}")
    
    db.close()


if __name__ == "__main__":
    asyncio.run(main())



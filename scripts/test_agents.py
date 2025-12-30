#!/usr/bin/env python3
"""Script to test individual agents and verify quality."""

import asyncio
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from market_sentiment.config.settings import get_settings
from market_sentiment.storage.database import Database
from market_sentiment.storage.persistence import PersistenceLayer
from market_sentiment.utils.logging import setup_logging, get_logger

# Source agents
from market_sentiment.agents.sources.sec_agent import SECAgent
from market_sentiment.agents.sources.fed_agent import FedAgent
from market_sentiment.agents.sources.bls_agent import BLSAgent
from market_sentiment.agents.sources.bea_agent import BEAAgent
from market_sentiment.agents.sources.vix_agent import VIXAgent

# Processing agents
from market_sentiment.agents.normalizer import NormalizerAgent
from market_sentiment.agents.extractor import ExtractorAgent
from market_sentiment.agents.quality_gate import QualityGateAgent
from market_sentiment.agents.aggregator import AggregatorAgent
from market_sentiment.agents.publisher import PublisherAgent


async def test_source_agents():
    """Test each source agent independently."""
    setup_logging()
    logger = get_logger(__name__)
    
    settings = get_settings()
    settings.ensure_directories()
    
    db = Database()
    
    # Use 24h window to get more data
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    
    print("=" * 60)
    print("TESTING SOURCE AGENTS (24h window)")
    print("=" * 60)
    
    all_documents = []
    
    # Test SEC Agent
    print("\n[1/5] Testing SEC Agent...")
    try:
        sec_agent = SECAgent()
        sec_docs = await sec_agent.fetch(since)
        print(f"  [OK] SEC: {len(sec_docs)} documents")
        for doc in sec_docs[:3]:
            print(f"     - {doc.title[:50]}...")
        all_documents.extend(sec_docs)
    except Exception as e:
        print(f"  [FAIL] SEC Error: {e}")
    
    # Test Fed Agent
    print("\n[2/5] Testing Fed Agent...")
    try:
        fed_agent = FedAgent()
        fed_docs = await fed_agent.fetch(since)
        print(f"  [OK] Fed: {len(fed_docs)} documents")
        for doc in fed_docs[:3]:
            print(f"     - {doc.title[:50]}...")
        all_documents.extend(fed_docs)
    except Exception as e:
        print(f"  [FAIL] Fed Error: {e}")
    
    # Test BLS Agent
    print("\n[3/5] Testing BLS Agent...")
    try:
        bls_agent = BLSAgent()
        bls_docs = await bls_agent.fetch(since)
        print(f"  [OK] BLS: {len(bls_docs)} documents")
        for doc in bls_docs[:3]:
            print(f"     - {doc.title[:50]}...")
        all_documents.extend(bls_docs)
    except Exception as e:
        print(f"  [FAIL] BLS Error: {e}")
    
    # Test BEA Agent
    print("\n[4/5] Testing BEA Agent...")
    try:
        bea_agent = BEAAgent()
        bea_docs = await bea_agent.fetch(since)
        print(f"  [OK] BEA: {len(bea_docs)} documents")
        for doc in bea_docs[:3]:
            print(f"     - {doc.title[:50]}...")
        all_documents.extend(bea_docs)
    except Exception as e:
        print(f"  [FAIL] BEA Error: {e}")
    
    # Test VIX Agent
    print("\n[5/5] Testing VIX Agent...")
    try:
        vix_agent = VIXAgent(database=db)
        vix_docs = await vix_agent.fetch(since)
        print(f"  [OK] VIX: {len(vix_docs)} documents")
        vix_data = db.get_latest_vix()
        if vix_data:
            print(f"     Latest: {vix_data.get('date')} - Close: {vix_data.get('close_price')}")
    except Exception as e:
        print(f"  [FAIL] VIX Error: {e}")
    
    return all_documents


async def test_processing_pipeline(documents):
    """Test processing agents with actual documents."""
    setup_logging()
    logger = get_logger(__name__)
    
    db = Database()
    persistence = PersistenceLayer(database=db)
    
    print("\n" + "=" * 60)
    print("TESTING PROCESSING AGENTS")
    print("=" * 60)
    
    if not documents:
        print("\n[WARN] No documents to process. Skipping processing tests.")
        return
    
    # Limit to 5 documents for testing
    test_docs = documents[:5]
    print(f"\nProcessing {len(test_docs)} documents...")
    
    # Test Normalizer
    print("\n[1/5] Testing Normalizer...")
    try:
        normalizer = NormalizerAgent()
        normalized = normalizer.normalize_batch(test_docs)
        print(f"  [OK] Normalized: {len(normalized)} documents")
        for doc in normalized[:2]:
            content = getattr(doc, 'normalized_content', None) or getattr(doc, 'raw_content', '')
            content_len = len(content) if content else 0
            print(f"     - {doc.title[:40]}... ({content_len} chars)")
    except Exception as e:
        print(f"  [FAIL] Normalizer Error: {e}")
        normalized = test_docs
    
    # Test Extractor (requires OpenAI API)
    print("\n[2/5] Testing Extractor (LLM)...")
    try:
        extractor = ExtractorAgent()
        signals = []
        for doc in normalized[:2]:  # Only 2 for cost
            signal = await extractor.extract(doc)
            if signal:
                signals.append(signal)
                print(f"  [OK] Extracted: {signal.sentiment.label.value} ({signal.sentiment.score:.2f})")
                print(f"     Summary: {signal.summary[:60]}...")
                if signal.key_drivers:
                    print(f"     Drivers: {len(signal.key_drivers)}")
                    for d in signal.key_drivers[:2]:
                        print(f"       - {d.driver[:40]}...")
    except Exception as e:
        print(f"  [FAIL] Extractor Error: {e}")
        signals = []
    
    # Test Quality Gate
    print("\n[3/5] Testing Quality Gate...")
    try:
        quality_gate = QualityGateAgent()
        valid_signals = []
        for signal in signals:
            result = quality_gate.validate(signal)
            if result.is_valid:
                valid_signals.append(signal)
                print(f"  [OK] Valid: {signal.sentiment.label.value}")
            else:
                reason = "; ".join(result.errors) if result.errors else "Unknown"
                print(f"  [WARN] Rejected: {reason}")
    except Exception as e:
        print(f"  [FAIL] Quality Gate Error: {e}")
        valid_signals = signals
    
    # Test Aggregator
    print("\n[4/5] Testing Aggregator...")
    try:
        aggregator = AggregatorAgent()
        snapshot = aggregator.aggregate(valid_signals)
        print(f"  [OK] Snapshot created: {snapshot.snapshot_id}")
        print(f"     Sentiment Index: {snapshot.sentiment_index:.2f}")
        print(f"     Sentiment Label: {snapshot.sentiment_label}")
        print(f"     VIX: {snapshot.regime.vix_level:.2f} ({snapshot.regime.vix_regime.value})")
        print(f"     Fear/Greed: {snapshot.regime.fear_greed_lite:.2f}")
        print(f"     Top Themes: {len(snapshot.top_themes)}")
        print(f"     Top Drivers: {len(snapshot.top_drivers)}")
    except Exception as e:
        print(f"  [FAIL] Aggregator Error: {e}")
        return
    
    # Test Publisher
    print("\n[5/5] Testing Publisher...")
    try:
        publisher = PublisherAgent(persistence=persistence)
        publisher.publish(snapshot, valid_signals)
        print(f"  [OK] Published snapshot: {snapshot.snapshot_id}")
        
        # Verify it was saved
        saved = persistence.get_latest_snapshot()
        if saved:
            print(f"     Verified in DB: {saved.snapshot_id}")
    except Exception as e:
        print(f"  [FAIL] Publisher Error: {e}")


async def main():
    """Main test function."""
    print("\n" + "=" * 60)
    print("MARKET SENTIMENT ANALYSIS - AGENT QUALITY TEST")
    print("=" * 60)
    
    # Test source agents
    documents = await test_source_agents()
    
    # Test processing pipeline
    await test_processing_pipeline(documents)
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())


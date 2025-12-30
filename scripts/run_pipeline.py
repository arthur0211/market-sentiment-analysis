#!/usr/bin/env python3
"""Script to run the market sentiment analysis pipeline."""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from market_sentiment.cli import run_pipeline

if __name__ == "__main__":
    run_pipeline()



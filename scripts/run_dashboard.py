#!/usr/bin/env python3
"""Script to run the Gradio dashboard."""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from market_sentiment.ui.dashboard import launch_dashboard

if __name__ == "__main__":
    print("Starting Market Sentiment Dashboard on http://127.0.0.1:7860")
    launch_dashboard(server_port=7860)

"""Source agents for data ingestion."""

from market_sentiment.agents.sources.sec_agent import SECAgent
from market_sentiment.agents.sources.fed_agent import FedAgent
from market_sentiment.agents.sources.bls_agent import BLSAgent
from market_sentiment.agents.sources.bea_agent import BEAAgent
from market_sentiment.agents.sources.vix_agent import VIXAgent
from market_sentiment.agents.sources.reddit_agent import RedditAgent
from market_sentiment.agents.sources.base import BaseSourceAgent

__all__ = [
    "BaseSourceAgent",
    "SECAgent",
    "FedAgent",
    "BLSAgent",
    "BEAAgent",
    "VIXAgent",
    "RedditAgent",
]



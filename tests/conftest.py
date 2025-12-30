"""Pytest configuration and fixtures."""

import pytest
from pathlib import Path
from datetime import datetime, timezone


@pytest.fixture
def test_data_dir(tmp_path: Path) -> Path:
    """Create a temporary data directory."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "snapshots").mkdir()
    (data_dir / "raw").mkdir()
    return data_dir


@pytest.fixture
def sample_rss_content() -> str:
    """Sample RSS feed content for testing."""
    return """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
        <channel>
            <title>Test Feed</title>
            <link>https://example.com</link>
            <description>Test RSS feed</description>
            <item>
                <title>Test Article</title>
                <link>https://example.com/article1</link>
                <pubDate>Mon, 20 Dec 2025 10:00:00 GMT</pubDate>
                <description>This is a test article about market conditions.</description>
            </item>
        </channel>
    </rss>
    """


@pytest.fixture
def sample_timestamp() -> datetime:
    """Sample UTC timestamp for testing."""
    return datetime(2025, 12, 20, 10, 0, 0, tzinfo=timezone.utc)



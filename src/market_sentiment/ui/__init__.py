"""UI components for Gradio dashboard."""

# Lazy imports to avoid circular dependencies
__all__ = ["create_dashboard", "launch_dashboard"]


def create_dashboard(*args, **kwargs):
    """Create the Gradio dashboard."""
    from market_sentiment.ui.dashboard import create_dashboard as _create
    return _create(*args, **kwargs)


def launch_dashboard(*args, **kwargs):
    """Launch the Gradio dashboard."""
    from market_sentiment.ui.dashboard import launch_dashboard as _launch
    return _launch(*args, **kwargs)

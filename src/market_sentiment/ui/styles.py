"""Premium CSS styles for Market Sentiment Dashboard."""

# Import Google Fonts
GOOGLE_FONTS = """
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap');
"""

# Premium Dark Theme CSS
PREMIUM_CSS = """
/* Base Theme */
:root {
    --primary-bg: #0a0f1a;
    --secondary-bg: #111827;
    --card-bg: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
    --border-color: #334155;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    
    /* Accent colors */
    --bullish: #22c55e;
    --bearish: #ef4444;
    --neutral: #f59e0b;
    --info: #3b82f6;
    
    /* Regime colors */
    --regime-low: #22c55e;
    --regime-normal: #3b82f6;
    --regime-elevated: #f59e0b;
    --regime-extreme: #ef4444;
}

/* Global styles */
.gradio-container {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    background: var(--primary-bg) !important;
    max-width: 1600px !important;
}

/* Main container */
.main {
    background: var(--primary-bg) !important;
}

/* Headers */
h1, h2, h3, h4, h5, h6 {
    color: var(--text-primary) !important;
    font-weight: 600 !important;
}

h1 {
    font-size: 2rem !important;
    background: linear-gradient(135deg, #60a5fa 0%, #a78bfa 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}

/* Tabs styling */
.tabs {
    background: var(--secondary-bg) !important;
    border-radius: 12px !important;
    padding: 4px !important;
}

.tab-nav {
    background: transparent !important;
    border: none !important;
}

.tab-nav button {
    background: transparent !important;
    color: var(--text-secondary) !important;
    border: none !important;
    padding: 12px 24px !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
}

.tab-nav button.selected {
    background: var(--card-bg) !important;
    color: var(--text-primary) !important;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3) !important;
}

.tab-nav button:hover:not(.selected) {
    background: rgba(59, 130, 246, 0.1) !important;
    color: var(--text-primary) !important;
}

/* Cards */
.card, .panel {
    background: var(--card-bg) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 16px !important;
    padding: 20px !important;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25) !important;
}

/* Input fields */
input, textarea, select {
    background: var(--secondary-bg) !important;
    border: 1px solid var(--border-color) !important;
    color: var(--text-primary) !important;
    border-radius: 8px !important;
}

input:focus, textarea:focus, select:focus {
    border-color: var(--info) !important;
    box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2) !important;
}

/* Number inputs - monospace font */
input[type="number"], .number-input input {
    font-family: 'JetBrains Mono', monospace !important;
    font-weight: 600 !important;
    font-size: 1.25rem !important;
}

/* Labels */
label, .label-wrap {
    color: var(--text-secondary) !important;
    font-weight: 500 !important;
    font-size: 0.875rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.05em !important;
}

/* Buttons */
button.primary {
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%) !important;
    border: none !important;
    color: white !important;
    font-weight: 600 !important;
    padding: 12px 24px !important;
    border-radius: 8px !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3) !important;
}

button.primary:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 20px rgba(59, 130, 246, 0.4) !important;
}

button.secondary {
    background: var(--secondary-bg) !important;
    border: 1px solid var(--border-color) !important;
    color: var(--text-primary) !important;
}

/* Dataframes */
.dataframe {
    background: var(--secondary-bg) !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}

.dataframe th {
    background: var(--card-bg) !important;
    color: var(--text-primary) !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    font-size: 0.75rem !important;
    letter-spacing: 0.05em !important;
    padding: 12px 16px !important;
}

.dataframe td {
    background: var(--secondary-bg) !important;
    color: var(--text-secondary) !important;
    padding: 12px 16px !important;
    border-bottom: 1px solid var(--border-color) !important;
}

.dataframe tr:hover td {
    background: rgba(59, 130, 246, 0.1) !important;
}

/* Plots */
.plot-container {
    background: var(--secondary-bg) !important;
    border-radius: 12px !important;
    padding: 16px !important;
}

/* Sliders */
.slider {
    --slider-color: var(--info) !important;
}

input[type="range"] {
    accent-color: var(--info) !important;
}

/* Chatbot */
.chatbot, 
[data-testid="chatbot"],
.chatbot-container,
.wrap.svelte-1pyw82y {
    background: #111827 !important;
    border-radius: 12px !important;
    border: 1px solid #334155 !important;
}

.chatbot .message,
.message-wrap {
    border-radius: 12px !important;
    padding: 12px 16px !important;
    margin: 8px 0 !important;
}

.chatbot .user,
.user-message {
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%) !important;
    color: white !important;
}

.chatbot .bot,
.bot-message {
    background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%) !important;
    color: #f1f5f9 !important;
    border: 1px solid #334155 !important;
}

/* Force dark chatbot background */
.chatbot .prose,
.chatbot-message-content {
    background: transparent !important;
    color: #f1f5f9 !important;
}

/* Chatbot container */
.gradio-chatbot {
    background: #111827 !important;
}

/* Accordion */
.accordion {
    background: var(--secondary-bg) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 12px !important;
}

.accordion-header {
    background: transparent !important;
    color: var(--text-primary) !important;
    padding: 16px !important;
}

/* Markdown */
.markdown-text {
    color: var(--text-secondary) !important;
}

.markdown-text strong {
    color: var(--text-primary) !important;
}

.markdown-text code {
    background: var(--secondary-bg) !important;
    color: var(--info) !important;
    padding: 2px 6px !important;
    border-radius: 4px !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* Custom sentiment classes */
.sentiment-bullish {
    color: var(--bullish) !important;
    font-weight: 600 !important;
}

.sentiment-bearish {
    color: var(--bearish) !important;
    font-weight: 600 !important;
}

.sentiment-neutral {
    color: var(--neutral) !important;
    font-weight: 600 !important;
}

/* Regime badges */
.regime-badge {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.regime-low {
    background: rgba(34, 197, 94, 0.2) !important;
    color: var(--regime-low) !important;
    border: 1px solid var(--regime-low) !important;
}

.regime-normal {
    background: rgba(59, 130, 246, 0.2) !important;
    color: var(--regime-normal) !important;
    border: 1px solid var(--regime-normal) !important;
}

.regime-elevated {
    background: rgba(245, 158, 11, 0.2) !important;
    color: var(--regime-elevated) !important;
    border: 1px solid var(--regime-elevated) !important;
}

.regime-extreme {
    background: rgba(239, 68, 68, 0.2) !important;
    color: var(--regime-extreme) !important;
    border: 1px solid var(--regime-extreme) !important;
}

/* Metric cards */
.metric-card {
    background: var(--card-bg) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 16px !important;
    padding: 24px !important;
    text-align: center;
}

.metric-value {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 2.5rem !important;
    font-weight: 700 !important;
    color: var(--text-primary) !important;
    line-height: 1.2 !important;
}

.metric-label {
    font-size: 0.875rem !important;
    color: var(--text-muted) !important;
    text-transform: uppercase !important;
    letter-spacing: 0.1em !important;
    margin-top: 8px !important;
}

.metric-delta {
    font-size: 0.875rem !important;
    font-weight: 500 !important;
    margin-top: 4px !important;
}

.metric-delta.positive {
    color: var(--bullish) !important;
}

.metric-delta.negative {
    color: var(--bearish) !important;
}

/* Evidence panel */
.evidence-panel {
    background: var(--card-bg) !important;
    border: 1px solid var(--border-color) !important;
    border-radius: 16px !important;
    padding: 24px !important;
}

.evidence-snippet {
    background: var(--primary-bg) !important;
    border-left: 4px solid var(--info) !important;
    padding: 16px !important;
    border-radius: 0 8px 8px 0 !important;
    font-style: italic !important;
    color: var(--text-secondary) !important;
}

/* Loading states */
.generating {
    opacity: 0.7 !important;
}

/* Scrollbars */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}

::-webkit-scrollbar-track {
    background: var(--primary-bg);
}

::-webkit-scrollbar-thumb {
    background: var(--border-color);
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: var(--text-muted);
}

/* Row layout helpers */
.row-equal > div {
    flex: 1 !important;
}

/* Animation */
@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}

.pulse {
    animation: pulse 2s ease-in-out infinite;
}

/* Status indicators */
.status-online {
    display: inline-block;
    width: 8px;
    height: 8px;
    background: var(--bullish);
    border-radius: 50%;
    margin-right: 8px;
    animation: pulse 2s ease-in-out infinite;
}

.status-offline {
    display: inline-block;
    width: 8px;
    height: 8px;
    background: var(--bearish);
    border-radius: 50%;
    margin-right: 8px;
}
"""

# Combined CSS
DASHBOARD_CSS = GOOGLE_FONTS + PREMIUM_CSS


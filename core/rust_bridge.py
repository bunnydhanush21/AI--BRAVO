"""
AI Bravo — Rust Core Python Bridge

Provides a clean import interface for the bravo_core Rust extension.
Falls back gracefully to pure Python implementations when Rust is unavailable.
"""

import logging

log = logging.getLogger("BravoCore")

# ── Try importing Rust extension ──
RUST_AVAILABLE = False
_rust_module = None

try:
    import bravo_core as _rust_module
    RUST_AVAILABLE = True
    log.info("⚡ bravo_core Rust extension loaded (v%s)", getattr(_rust_module, "__version__", "unknown"))
except ImportError:
    log.info("🐍 bravo_core Rust extension not available — using pure Python fallback")

# ── Public API: classes that fall through to Rust or Python ──


def get_signal_processor(lookback: int = 5):
    """Get a signal processor — Rust if available, else Python PatternDetector."""
    if RUST_AVAILABLE:
        return _rust_module.SignalProcessor(lookback)
    from ai.pattern_detector import PatternDetector
    return PatternDetector(lookback=lookback)


def get_nano_tracker(capacity: int = 500):
    """Get a latency tracker — Rust NanoTracker if available, else Python LatencyTracker."""
    if RUST_AVAILABLE:
        return _rust_module.NanoTracker(capacity)
    from core.engine import LatencyTracker
    return LatencyTracker(maxlen=capacity)


def get_tick_engine(buffer_capacity: int = 500):
    """Get a tick data engine — Rust if available, else None."""
    if RUST_AVAILABLE:
        return _rust_module.TickEngine(buffer_capacity)
    return None


def get_execution_pipeline(capacity: int = 1024):
    """Get a lock-free execution pipeline — Rust if available, else None."""
    if RUST_AVAILABLE:
        return _rust_module.ExecutionPipeline(capacity)
    return None


def get_orderbook_analyzer(max_history: int = 200, extreme_ratio: float = 3.0, anomaly_mult: float = 2.0):
    """Get an orderbook analyzer — Rust if available, else None."""
    if RUST_AVAILABLE:
        return _rust_module.OrderBookAnalyzer(max_history, extreme_ratio, anomaly_mult)
    return None

def get_bybit_client(api_key: str, api_secret: str, testnet: bool = False):
    """Get the Rust Bybit client if available, else None."""
    if RUST_AVAILABLE and hasattr(_rust_module, "BybitClient"):
        return _rust_module.BybitClient(api_key, api_secret, testnet)
    return None


# ── Direct access for advanced usage ──
if RUST_AVAILABLE:
    SignalProcessor = _rust_module.SignalProcessor
    NanoTracker = _rust_module.NanoTracker
    TickEngine = _rust_module.TickEngine
    ExecutionPipeline = _rust_module.ExecutionPipeline
    OrderBookAnalyzer = _rust_module.OrderBookAnalyzer
    OrderRequest = _rust_module.OrderRequest
    Candle = _rust_module.Candle
    if hasattr(_rust_module, "BybitClient"):
        BybitClient = _rust_module.BybitClient

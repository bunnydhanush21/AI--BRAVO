"""
Benchmark Tests: Rust bravo_core vs Python implementations.

Compares latency of critical hot-path operations.
Run: .venv/bin/python -m pytest tests/test_benchmark.py -v -s
"""

import time
import math
import pytest
import numpy as np

# ── Generate test data ──
np.random.seed(42)
PRICE_DATA = (np.cumsum(np.random.randn(1000) * 0.001) + 100.0).tolist()
HIGH_DATA = [p + abs(np.random.randn() * 0.002) for p in PRICE_DATA]
LOW_DATA = [p - abs(np.random.randn() * 0.002) for p in PRICE_DATA]


def _benchmark(fn, *args, iterations=100):
    """Run a function N times and return (avg_us, min_us, max_us)."""
    times = []
    for _ in range(iterations):
        t0 = time.perf_counter_ns()
        fn(*args)
        elapsed_us = (time.perf_counter_ns() - t0) / 1_000.0
        times.append(elapsed_us)
    return {
        "avg_us": sum(times) / len(times),
        "min_us": min(times),
        "max_us": max(times),
        "p50_us": sorted(times)[len(times) // 2],
        "p95_us": sorted(times)[int(len(times) * 0.95)],
    }


class TestRustAvailability:
    """Verify Rust extension loads."""

    def test_import(self):
        import bravo_core
        assert hasattr(bravo_core, '__version__')
        assert bravo_core.__version__ == "0.1.0"

    def test_classes_available(self):
        import bravo_core
        assert hasattr(bravo_core, 'SignalProcessor')
        assert hasattr(bravo_core, 'NanoTracker')
        assert hasattr(bravo_core, 'TickEngine')
        assert hasattr(bravo_core, 'ExecutionPipeline')
        assert hasattr(bravo_core, 'OrderBookAnalyzer')


class TestSignalProcessorBenchmark:
    """Benchmark Rust SignalProcessor vs Python PatternDetector."""

    def test_ema_benchmark(self):
        import bravo_core
        sp = bravo_core.SignalProcessor(5)

        stats = _benchmark(sp.compute_ema, PRICE_DATA, 20)
        print(f"\n  Rust EMA (1000 points, period=20): {stats['avg_us']:.1f}μs avg, {stats['p50_us']:.1f}μs p50")
        assert stats['avg_us'] < 500, f"EMA too slow: {stats['avg_us']}μs"

    def test_rsi_benchmark(self):
        import bravo_core
        sp = bravo_core.SignalProcessor(5)

        stats = _benchmark(sp.compute_rsi, PRICE_DATA, 14)
        print(f"\n  Rust RSI (1000 points, period=14): {stats['avg_us']:.1f}μs avg, {stats['p50_us']:.1f}μs p50")
        assert stats['avg_us'] < 500, f"RSI too slow: {stats['avg_us']}μs"

    def test_atr_benchmark(self):
        import bravo_core
        sp = bravo_core.SignalProcessor(5)

        stats = _benchmark(sp.compute_atr, HIGH_DATA, LOW_DATA, PRICE_DATA, 14)
        print(f"\n  Rust ATR (1000 points, period=14): {stats['avg_us']:.1f}μs avg, {stats['p50_us']:.1f}μs p50")
        assert stats['avg_us'] < 500, f"ATR too slow: {stats['avg_us']}μs"

    def test_swing_detection_benchmark(self):
        import bravo_core
        sp = bravo_core.SignalProcessor(5)

        stats = _benchmark(sp.find_swing_points, PRICE_DATA, 5)
        print(f"\n  Rust Swing Detection (1000 points): {stats['avg_us']:.1f}μs avg, {stats['p50_us']:.1f}μs p50")
        assert stats['avg_us'] < 500, f"Swing detection too slow: {stats['avg_us']}μs"

    def test_python_vs_rust_swing(self):
        """Compare Python vs Rust swing detection speed."""
        import bravo_core
        from ai.pattern_detector import PatternDetector

        rust_sp = bravo_core.SignalProcessor(5)
        py_pd = PatternDetector(lookback=5)

        prices_np = np.array(PRICE_DATA)

        rust_stats = _benchmark(rust_sp.find_swing_points, PRICE_DATA, 5)
        py_stats = _benchmark(py_pd._find_swings, prices_np)

        speedup = py_stats['avg_us'] / rust_stats['avg_us'] if rust_stats['avg_us'] > 0 else float('inf')
        print(f"\n  Python swing: {py_stats['avg_us']:.1f}μs | Rust swing: {rust_stats['avg_us']:.1f}μs | Speedup: {speedup:.0f}x")

    def test_full_analysis_benchmark(self):
        import bravo_core
        sp = bravo_core.SignalProcessor(5)
        rsi = sp.compute_rsi(PRICE_DATA, 14)

        stats = _benchmark(sp.analyze, PRICE_DATA, rsi)
        print(f"\n  Rust Full Analysis (1000 points): {stats['avg_us']:.1f}μs avg, {stats['p50_us']:.1f}μs p50")
        assert stats['avg_us'] < 1000, f"Full analysis too slow: {stats['avg_us']}μs"


class TestNanoTrackerBenchmark:
    """Benchmark Rust NanoTracker."""

    def test_record_latency(self):
        import bravo_core
        tracker = bravo_core.NanoTracker(500)

        def record_once():
            start = tracker.now_ns()
            tracker.record("test", start)

        stats = _benchmark(record_once, iterations=1000)
        print(f"\n  Rust NanoTracker record: {stats['avg_us']:.3f}μs avg, {stats['p50_us']:.3f}μs p50")

    def test_report_generation(self):
        import bravo_core
        tracker = bravo_core.NanoTracker(500)
        for _ in range(200):
            s = tracker.now_ns()
            tracker.record("stage_a", s)
            s = tracker.now_ns()
            tracker.record("stage_b", s)

        stats = _benchmark(tracker.report, iterations=100)
        print(f"\n  Rust NanoTracker report: {stats['avg_us']:.1f}μs avg")


class TestTickEngineBenchmark:
    """Benchmark Rust TickEngine."""

    def test_json_ingest_speed(self):
        import bravo_core
        import json

        engine = bravo_core.TickEngine(500)
        candles = [{"t": i, "o": 1.08 + i * 0.001, "h": 1.09 + i * 0.001,
                     "l": 1.07 + i * 0.001, "c": 1.085 + i * 0.001, "v": 1000.0}
                    for i in range(100)]
        json_str = json.dumps(candles)

        stats = _benchmark(engine.ingest_json, "EURUSD", json_str)
        print(f"\n  Rust JSON ingest (100 candles): {stats['avg_us']:.1f}μs avg")

    def test_snapshot_speed(self):
        import bravo_core
        import json

        engine = bravo_core.TickEngine(500)
        for asset in ["EURUSD", "GBPUSD", "XAUUSD", "US30"]:
            candles = [{"t": i, "o": 100.0, "h": 101.0, "l": 99.0, "c": 100.5, "v": 500.0}
                       for i in range(200)]
            engine.ingest_json(asset, json.dumps(candles))

        stats = _benchmark(engine.snapshot, iterations=100)
        print(f"\n  Rust Market Snapshot (4 assets): {stats['avg_us']:.1f}μs avg")


class TestExecutionPipelineBenchmark:
    """Benchmark Rust ExecutionPipeline."""

    def test_submit_latency(self):
        import bravo_core
        pipeline = bravo_core.ExecutionPipeline(4096)

        def submit_one():
            order = bravo_core.OrderRequest("EURUSD", "BUY", 0.1, 1.08, 1.09)
            pipeline.submit(order)

        stats = _benchmark(submit_one, iterations=1000)
        print(f"\n  Rust order submit: {stats['avg_us']:.3f}μs avg, {stats['p50_us']:.3f}μs p50")

    def test_drain_with_priority(self):
        import bravo_core
        pipeline = bravo_core.ExecutionPipeline(4096)

        # Submit mixed priority orders
        pipeline.submit(bravo_core.OrderRequest("EURUSD", "BUY", 0.1, 1.08, 1.09))
        pipeline.submit(bravo_core.OrderRequest("GBPUSD", "CLOSE", 0.0, 0.0, 0.0, "123"))
        pipeline.submit(bravo_core.OrderRequest("XAUUSD", "SELL", 0.5, 2340, 2320))

        orders = pipeline.drain()
        assert len(orders) == 3
        assert orders[0].action == "CLOSE"  # CLOSE has highest priority
        print(f"\n  Priority ordering verified: {[o.action for o in orders]}")


class TestOrderBookBenchmark:
    """Benchmark Rust OrderBookAnalyzer."""

    def test_imbalance_speed(self):
        import bravo_core
        analyzer = bravo_core.OrderBookAnalyzer()

        stats = _benchmark(analyzer.compute_imbalance, 150.0, 50.0)
        print(f"\n  Rust imbalance calc: {stats['avg_us']:.3f}μs avg")

    def test_spread_analysis_speed(self):
        import bravo_core
        analyzer = bravo_core.OrderBookAnalyzer()
        spreads = [1.5 + np.random.randn() * 0.3 for _ in range(100)]

        stats = _benchmark(analyzer.analyze_spreads, spreads)
        print(f"\n  Rust spread analysis (100 samples): {stats['avg_us']:.1f}μs avg")

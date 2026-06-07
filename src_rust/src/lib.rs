// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// bravo_core — Rust-Powered Trading Execution Core
//
// PyO3 module root. Exposes all high-performance components to Python.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;

mod signal_processor;
mod execution_pipeline;
mod tick_engine;
mod orderbook;
mod latency;
mod bybit_client;

use bybit_client::BybitClient;

/// AI Bravo Rust Execution Core
///
/// High-performance trading pipeline components:
/// - SignalProcessor: SIMD-optimized technical indicators
/// - ExecutionPipeline: Lock-free order queue
/// - TickEngine: Zero-copy tick data processing
/// - OrderBook: Imbalance and spread analysis
/// - NanoTracker: Nanosecond-precision latency tracking
#[pymodule]
fn bravo_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Signal processing
    m.add_class::<signal_processor::SignalProcessor>()?;

    // Execution pipeline
    m.add_class::<execution_pipeline::ExecutionPipeline>()?;
    m.add_class::<execution_pipeline::OrderRequest>()?;

    // Tick engine
    m.add_class::<tick_engine::TickEngine>()?;
    m.add_class::<tick_engine::Candle>()?;

    // Order book
    m.add_class::<orderbook::OrderBookAnalyzer>()?;

    // Latency tracker
    m.add_class::<latency::NanoTracker>()?;

    // Bybit Client
    m.add_class::<BybitClient>()?;

    // Module metadata
    m.add("__version__", "0.1.0")?;
    m.add("__description__", "Rust-powered trading execution core")?;

    Ok(())
}

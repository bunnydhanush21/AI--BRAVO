// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// tick_engine.rs — Zero-Copy Tick Data Processor
//
// High-speed market data ingestion with ring buffers per asset.
// Supports batch indicator computation on ingested data.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde::Deserialize;
use std::collections::HashMap;

/// A single OHLCV candle.
#[pyclass]
#[derive(Clone, Debug, Deserialize)]
pub struct Candle {
    #[pyo3(get)]
    pub t: i64,  // timestamp
    #[pyo3(get)]
    pub o: f64,  // open
    #[pyo3(get)]
    pub h: f64,  // high
    #[pyo3(get)]
    pub l: f64,  // low
    #[pyo3(get)]
    pub c: f64,  // close
    #[pyo3(get)]
    pub v: f64,  // volume
}

#[pymethods]
impl Candle {
    #[new]
    #[pyo3(signature = (t, o, h, l, c, v = 0.0))]
    fn new(t: i64, o: f64, h: f64, l: f64, c: f64, v: f64) -> Self {
        Candle { t, o, h, l, c, v }
    }

    fn __repr__(&self) -> String {
        format!(
            "Candle(t={}, o={:.5}, h={:.5}, l={:.5}, c={:.5}, v={:.0})",
            self.t, self.o, self.h, self.l, self.c, self.v
        )
    }
}

/// Ring buffer for candle data per asset.
struct CandleBuffer {
    data: Vec<Candle>,
    capacity: usize,
}

impl CandleBuffer {
    fn new(capacity: usize) -> Self {
        CandleBuffer {
            data: Vec::with_capacity(capacity),
            capacity,
        }
    }

    fn push(&mut self, candle: Candle) {
        if self.data.len() >= self.capacity {
            self.data.remove(0); // FIFO eviction
        }
        self.data.push(candle);
    }

    fn closes(&self) -> Vec<f64> {
        self.data.iter().map(|c| c.c).collect()
    }

    fn highs(&self) -> Vec<f64> {
        self.data.iter().map(|c| c.h).collect()
    }

    fn lows(&self) -> Vec<f64> {
        self.data.iter().map(|c| c.l).collect()
    }

    fn last(&self) -> Option<&Candle> {
        self.data.last()
    }
}

/// High-speed tick/candle data engine.
/// Maintains per-asset ring buffers and provides batch operations.
#[pyclass]
pub struct TickEngine {
    buffers: HashMap<String, CandleBuffer>,
    buffer_capacity: usize,
    total_ingested: u64,
}

#[pymethods]
impl TickEngine {
    #[new]
    #[pyo3(signature = (buffer_capacity = 500))]
    fn new(buffer_capacity: usize) -> Self {
        TickEngine {
            buffers: HashMap::new(),
            buffer_capacity,
            total_ingested: 0,
        }
    }

    /// Ingest a single candle for an asset.
    fn ingest(&mut self, asset: String, candle: Candle) {
        let buffer = self
            .buffers
            .entry(asset)
            .or_insert_with(|| CandleBuffer::new(self.buffer_capacity));
        buffer.push(candle);
        self.total_ingested += 1;
    }

    /// Ingest candles from a JSON string (zero-copy parse).
    /// JSON format: [{"t": ..., "o": ..., "h": ..., "l": ..., "c": ..., "v": ...}, ...]
    fn ingest_json(&mut self, asset: String, json_data: &str) -> PyResult<usize> {
        let candles: Vec<Candle> = serde_json::from_str(json_data).map_err(|e| {
            pyo3::exceptions::PyValueError::new_err(format!("JSON parse error: {}", e))
        })?;
        let count = candles.len();
        let buffer = self
            .buffers
            .entry(asset)
            .or_insert_with(|| CandleBuffer::new(self.buffer_capacity));
        for candle in candles {
            buffer.push(candle);
        }
        self.total_ingested += count as u64;
        Ok(count)
    }

    /// Get closes array for an asset.
    fn get_closes(&self, asset: &str) -> Vec<f64> {
        self.buffers
            .get(asset)
            .map(|b| b.closes())
            .unwrap_or_default()
    }

    /// Get highs array for an asset.
    fn get_highs(&self, asset: &str) -> Vec<f64> {
        self.buffers
            .get(asset)
            .map(|b| b.highs())
            .unwrap_or_default()
    }

    /// Get lows array for an asset.
    fn get_lows(&self, asset: &str) -> Vec<f64> {
        self.buffers
            .get(asset)
            .map(|b| b.lows())
            .unwrap_or_default()
    }

    /// Get the last candle for an asset.
    fn get_last_candle(&self, asset: &str) -> Option<Candle> {
        self.buffers.get(asset).and_then(|b| b.last().cloned())
    }

    /// Get the current price (last close) for an asset.
    fn get_price(&self, asset: &str) -> Option<f64> {
        self.buffers
            .get(asset)
            .and_then(|b| b.last().map(|c| c.c))
    }

    /// Get a full market snapshot for all tracked assets.
    fn snapshot<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        for (asset, buffer) in &self.buffers {
            let asset_dict = PyDict::new(py);
            if let Some(last) = buffer.last() {
                asset_dict.set_item("price", last.c)?;
                asset_dict.set_item("high", last.h)?;
                asset_dict.set_item("low", last.l)?;
                asset_dict.set_item("volume", last.v)?;
                asset_dict.set_item("candle_count", buffer.data.len())?;
            }
            dict.set_item(asset, asset_dict)?;
        }
        dict.set_item("_total_ingested", self.total_ingested)?;
        Ok(dict)
    }

    /// List all tracked assets.
    fn assets(&self) -> Vec<String> {
        self.buffers.keys().cloned().collect()
    }

    /// Get total number of candles ingested.
    fn total_ingested(&self) -> u64 {
        self.total_ingested
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_candle_ingest() {
        let mut engine = TickEngine::new(100);
        engine.ingest(
            "EURUSD".into(),
            Candle::new(1000, 1.08, 1.09, 1.07, 1.085, 1000.0),
        );
        assert_eq!(engine.get_price("EURUSD"), Some(1.085));
        assert_eq!(engine.total_ingested(), 1);
    }

    #[test]
    fn test_json_ingest() {
        let mut engine = TickEngine::new(100);
        let json = r#"[
            {"t": 1, "o": 1.08, "h": 1.09, "l": 1.07, "c": 1.085, "v": 100},
            {"t": 2, "o": 1.085, "h": 1.095, "l": 1.08, "c": 1.09, "v": 200}
        ]"#;
        let count = engine.ingest_json("EURUSD".into(), json).unwrap();
        assert_eq!(count, 2);
        assert_eq!(engine.get_closes("EURUSD"), vec![1.085, 1.09]);
    }

    #[test]
    fn test_buffer_overflow() {
        let mut engine = TickEngine::new(3);
        for i in 0..5 {
            engine.ingest(
                "X".into(),
                Candle::new(i, i as f64, i as f64, i as f64, i as f64, 0.0),
            );
        }
        // Only last 3 should remain
        assert_eq!(engine.get_closes("X").len(), 3);
        assert_eq!(engine.get_closes("X"), vec![2.0, 3.0, 4.0]);
    }
}

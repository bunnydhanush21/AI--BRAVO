// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// latency.rs — Nanosecond-Precision Latency Tracker
//
// Zero-allocation ring buffer for per-stage latency recording.
// Provides p50, p95, p99 percentile statistics.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::time::Instant;

/// A fixed-size ring buffer for f64 values.
struct RingBuffer {
    data: Vec<f64>,
    head: usize,
    len: usize,
    capacity: usize,
}

impl RingBuffer {
    fn new(capacity: usize) -> Self {
        RingBuffer {
            data: vec![0.0; capacity],
            head: 0,
            len: 0,
            capacity,
        }
    }

    fn push(&mut self, value: f64) {
        self.data[self.head] = value;
        self.head = (self.head + 1) % self.capacity;
        if self.len < self.capacity {
            self.len += 1;
        }
    }

    fn values(&self) -> Vec<f64> {
        if self.len < self.capacity {
            self.data[..self.len].to_vec()
        } else {
            // Reconstruct in order
            let mut result = Vec::with_capacity(self.capacity);
            result.extend_from_slice(&self.data[self.head..]);
            result.extend_from_slice(&self.data[..self.head]);
            result
        }
    }

    fn stats(&self) -> (f64, f64, f64, f64, f64, f64, f64, usize) {
        if self.len == 0 {
            return (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0);
        }

        let mut sorted = self.values();
        sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());

        let n = sorted.len();
        let sum: f64 = sorted.iter().sum();
        let avg = sum / n as f64;
        let min = sorted[0];
        let max = sorted[n - 1];
        let p50 = sorted[n / 2];
        let p95 = sorted[(n as f64 * 0.95) as usize];
        let p99 = sorted[((n as f64 * 0.99) as usize).min(n - 1)];

        (avg, min, max, p50, p95, p99, sum, n)
    }
}

/// Nanosecond-precision latency tracker with percentile statistics.
/// Tracks multiple named stages (data_ingest, signal_gen, execution, etc.).
#[pyclass]
pub struct NanoTracker {
    stages: std::collections::HashMap<String, RingBuffer>,
    capacity: usize,
    epoch: Instant,
}

#[pymethods]
impl NanoTracker {
    #[new]
    #[pyo3(signature = (capacity = 500))]
    fn new(capacity: usize) -> Self {
        NanoTracker {
            stages: std::collections::HashMap::new(),
            capacity,
            epoch: Instant::now(),
        }
    }

    /// Get current high-resolution timestamp in nanoseconds.
    /// Use this as the "start" value, then pass to record().
    fn now_ns(&self) -> u64 {
        self.epoch.elapsed().as_nanos() as u64
    }

    /// Record a latency measurement for a named stage.
    /// `start_ns` should be the value returned by `now_ns()`.
    #[pyo3(signature = (stage, start_ns))]
    fn record(&mut self, stage: &str, start_ns: u64) -> f64 {
        let elapsed_ns = self.epoch.elapsed().as_nanos() as u64 - start_ns;
        let elapsed_us = elapsed_ns as f64 / 1_000.0;

        let buffer = self
            .stages
            .entry(stage.to_string())
            .or_insert_with(|| RingBuffer::new(self.capacity));
        buffer.push(elapsed_us);
        elapsed_us
    }

    /// Record a pre-computed latency value in microseconds.
    #[pyo3(signature = (stage, latency_us))]
    fn record_value(&mut self, stage: &str, latency_us: f64) {
        let buffer = self
            .stages
            .entry(stage.to_string())
            .or_insert_with(|| RingBuffer::new(self.capacity));
        buffer.push(latency_us);
    }

    /// Get a full report for all stages.
    /// Returns dict of stage → {avg_us, min_us, max_us, p50_us, p95_us, p99_us, samples}.
    fn report<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let report = PyDict::new(py);

        for (stage, buffer) in &self.stages {
            let (avg, min, max, p50, p95, p99, _sum, samples) = buffer.stats();
            let stage_dict = PyDict::new(py);
            stage_dict.set_item("avg_us", (avg * 100.0).round() / 100.0)?;
            stage_dict.set_item("min_us", (min * 100.0).round() / 100.0)?;
            stage_dict.set_item("max_us", (max * 100.0).round() / 100.0)?;
            stage_dict.set_item("p50_us", (p50 * 100.0).round() / 100.0)?;
            stage_dict.set_item("p95_us", (p95 * 100.0).round() / 100.0)?;
            stage_dict.set_item("p99_us", (p99 * 100.0).round() / 100.0)?;
            stage_dict.set_item("samples", samples)?;
            report.set_item(stage, stage_dict)?;
        }

        Ok(report)
    }

    /// Get report for a single stage.
    fn stage_report<'py>(&self, py: Python<'py>, stage: &str) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        if let Some(buffer) = self.stages.get(stage) {
            let (avg, min, max, p50, p95, p99, _sum, samples) = buffer.stats();
            dict.set_item("avg_us", (avg * 100.0).round() / 100.0)?;
            dict.set_item("min_us", (min * 100.0).round() / 100.0)?;
            dict.set_item("max_us", (max * 100.0).round() / 100.0)?;
            dict.set_item("p50_us", (p50 * 100.0).round() / 100.0)?;
            dict.set_item("p95_us", (p95 * 100.0).round() / 100.0)?;
            dict.set_item("p99_us", (p99 * 100.0).round() / 100.0)?;
            dict.set_item("samples", samples)?;
        }
        Ok(dict)
    }

    /// Reset all tracked stages.
    fn reset(&mut self) {
        self.stages.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_ring_buffer() {
        let mut buf = RingBuffer::new(3);
        buf.push(1.0);
        buf.push(2.0);
        buf.push(3.0);
        buf.push(4.0); // Overwrites 1.0
        assert_eq!(buf.values(), vec![2.0, 3.0, 4.0]);
    }

    #[test]
    fn test_percentiles() {
        let mut buf = RingBuffer::new(100);
        for i in 1..=100 {
            buf.push(i as f64);
        }
        let (avg, min, max, p50, p95, p99, _, n) = buf.stats();
        assert_eq!(n, 100);
        assert!((avg - 50.5).abs() < 0.01);
        assert_eq!(min, 1.0);
        assert_eq!(max, 100.0);
        assert_eq!(p50, 51.0);
        assert_eq!(p95, 96.0);
    }

    #[test]
    fn test_nano_tracker() {
        let mut tracker = NanoTracker::new(100);
        let start = tracker.now_ns();
        // Simulate some work
        for _ in 0..1000 {
            std::hint::black_box(42);
        }
        let elapsed = tracker.record("test_stage", start);
        assert!(elapsed >= 0.0);
    }
}

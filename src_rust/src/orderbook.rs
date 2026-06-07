// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// orderbook.rs — Order Book Imbalance & Spread Analysis
//
// Ultra-fast L2 order book analysis for detecting:
// - Bid/Ask volume imbalances
// - Spread anomalies (vs rolling average)
// - Liquidity grabs
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;
use pyo3::types::PyDict;

/// Order book analyzer with rolling statistics.
#[pyclass]
pub struct OrderBookAnalyzer {
    spread_history: Vec<f64>,
    max_history: usize,
    extreme_imbalance_ratio: f64,
    spread_anomaly_mult: f64,
}

#[pymethods]
impl OrderBookAnalyzer {
    #[new]
    #[pyo3(signature = (max_history = 200, extreme_ratio = 3.0, anomaly_mult = 2.0))]
    fn new(max_history: usize, extreme_ratio: f64, anomaly_mult: f64) -> Self {
        OrderBookAnalyzer {
            spread_history: Vec::with_capacity(max_history),
            max_history,
            extreme_imbalance_ratio: extreme_ratio,
            spread_anomaly_mult: anomaly_mult,
        }
    }

    /// Compute bid/ask volume imbalance ratio.
    /// Returns (ratio, is_extreme, direction).
    /// Direction: "BULLISH" if bids dominate, "BEARISH" if asks dominate, "NEUTRAL".
    #[pyo3(signature = (bid_volume, ask_volume))]
    fn compute_imbalance(&self, bid_volume: f64, ask_volume: f64) -> (f64, bool, String) {
        if ask_volume <= 0.0 || bid_volume <= 0.0 {
            return (1.0, false, "NEUTRAL".to_string());
        }

        let ratio = bid_volume / ask_volume;
        let extreme = ratio >= self.extreme_imbalance_ratio
            || ratio <= 1.0 / self.extreme_imbalance_ratio;

        let direction = if ratio >= self.extreme_imbalance_ratio {
            "BULLISH"
        } else if ratio <= 1.0 / self.extreme_imbalance_ratio {
            "BEARISH"
        } else {
            "NEUTRAL"
        };

        (ratio, extreme, direction.to_string())
    }

    /// Record a spread value and check for anomaly.
    /// Returns (is_anomaly, current_spread, avg_spread).
    #[pyo3(signature = (spread))]
    fn record_spread(&mut self, spread: f64) -> (bool, f64, f64) {
        self.spread_history.push(spread);
        if self.spread_history.len() > self.max_history {
            self.spread_history.remove(0);
        }

        if self.spread_history.len() < 10 {
            return (false, spread, spread);
        }

        let avg: f64 =
            self.spread_history.iter().sum::<f64>() / self.spread_history.len() as f64;
        let is_anomaly = spread > avg * self.spread_anomaly_mult;

        (is_anomaly, spread, avg)
    }

    /// Batch analyze spreads. Returns Vec<(is_anomaly, spread, avg)>.
    #[pyo3(signature = (spreads))]
    fn analyze_spreads(&mut self, spreads: Vec<f64>) -> Vec<(bool, f64, f64)> {
        spreads
            .into_iter()
            .map(|s| self.record_spread(s))
            .collect()
    }

    /// Detect liquidity grab pattern from consecutive imbalance readings.
    /// A liquidity grab occurs when extreme imbalance flips direction quickly.
    #[pyo3(signature = (imbalance_ratios, window = 5))]
    fn detect_liquidity_grab(&self, imbalance_ratios: Vec<f64>, window: usize) -> bool {
        if imbalance_ratios.len() < window {
            return false;
        }

        let recent = &imbalance_ratios[imbalance_ratios.len() - window..];

        // Check for a spike-and-reversal pattern
        let mut had_extreme_bid = false;
        let mut had_extreme_ask = false;
        for &r in recent {
            if r >= self.extreme_imbalance_ratio {
                had_extreme_bid = true;
            }
            if r <= 1.0 / self.extreme_imbalance_ratio {
                had_extreme_ask = true;
            }
        }

        // Liquidity grab: both extremes appeared within the window
        had_extreme_bid && had_extreme_ask
    }

    /// Get full analysis report.
    fn report<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        let avg = if self.spread_history.is_empty() {
            0.0
        } else {
            self.spread_history.iter().sum::<f64>() / self.spread_history.len() as f64
        };
        dict.set_item("spread_samples", self.spread_history.len())?;
        dict.set_item("avg_spread", avg)?;
        dict.set_item("max_spread", self.spread_history.iter().cloned().fold(0.0_f64, f64::max))?;
        dict.set_item("min_spread", self.spread_history.iter().cloned().fold(f64::MAX, f64::min))?;
        Ok(dict)
    }

    /// Reset all internal state.
    fn reset(&mut self) {
        self.spread_history.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_imbalance_neutral() {
        let analyzer = OrderBookAnalyzer::new(200, 3.0, 2.0);
        let (ratio, extreme, dir) = analyzer.compute_imbalance(100.0, 100.0);
        assert!((ratio - 1.0).abs() < 0.01);
        assert!(!extreme);
        assert_eq!(dir, "NEUTRAL");
    }

    #[test]
    fn test_imbalance_bullish() {
        let analyzer = OrderBookAnalyzer::new(200, 3.0, 2.0);
        let (ratio, extreme, dir) = analyzer.compute_imbalance(400.0, 100.0);
        assert!(ratio > 3.0);
        assert!(extreme);
        assert_eq!(dir, "BULLISH");
    }

    #[test]
    fn test_spread_anomaly() {
        let mut analyzer = OrderBookAnalyzer::new(200, 3.0, 2.0);
        // Fill with normal spreads
        for _ in 0..20 {
            analyzer.record_spread(1.0);
        }
        // Insert anomalous spread
        let (is_anomaly, _, _) = analyzer.record_spread(5.0);
        assert!(is_anomaly);
    }

    #[test]
    fn test_liquidity_grab() {
        let analyzer = OrderBookAnalyzer::new(200, 3.0, 2.0);
        let ratios = vec![1.0, 5.0, 1.0, 0.2, 1.0]; // Extreme bid → extreme ask
        assert!(analyzer.detect_liquidity_grab(ratios, 5));
    }
}

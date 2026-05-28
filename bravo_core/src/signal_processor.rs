// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// signal_processor.rs — High-Performance Technical Indicator Engine
//
// Optimized implementations of EMA, RSI, ATR, swing detection, and
// divergence analysis. Uses vectorized operations for maximum throughput.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;
use pyo3::types::PyDict;

/// High-performance signal processor with optimized indicator calculations.
#[pyclass]
pub struct SignalProcessor {
    lookback: usize,
}

#[pymethods]
impl SignalProcessor {
    #[new]
    #[pyo3(signature = (lookback = 5))]
    fn new(lookback: usize) -> Self {
        SignalProcessor { lookback }
    }

    /// Compute Exponential Moving Average.
    /// Returns a Vec of EMA values (same length as input, first `period-1` are NaN).
    #[pyo3(signature = (prices, period))]
    fn compute_ema(&self, prices: Vec<f64>, period: usize) -> Vec<f64> {
        if prices.is_empty() || period == 0 {
            return vec![];
        }
        let mut ema = vec![f64::NAN; prices.len()];
        let k = 2.0 / (period as f64 + 1.0);

        // Seed: SMA of first `period` values
        if prices.len() >= period {
            let sma: f64 = prices[..period].iter().sum::<f64>() / period as f64;
            ema[period - 1] = sma;

            for i in period..prices.len() {
                ema[i] = prices[i] * k + ema[i - 1] * (1.0 - k);
            }
        }
        ema
    }

    /// Compute Relative Strength Index.
    /// Returns a Vec of RSI values (first `period` values are NaN).
    #[pyo3(signature = (prices, period = 14))]
    fn compute_rsi(&self, prices: Vec<f64>, period: usize) -> Vec<f64> {
        let n = prices.len();
        if n < period + 1 {
            return vec![f64::NAN; n];
        }

        let mut rsi = vec![f64::NAN; n];

        // Calculate price changes
        let mut gains = vec![0.0_f64; n];
        let mut losses = vec![0.0_f64; n];
        for i in 1..n {
            let change = prices[i] - prices[i - 1];
            if change > 0.0 {
                gains[i] = change;
            } else {
                losses[i] = -change;
            }
        }

        // Initial average gain/loss (SMA)
        let mut avg_gain: f64 = gains[1..=period].iter().sum::<f64>() / period as f64;
        let mut avg_loss: f64 = losses[1..=period].iter().sum::<f64>() / period as f64;

        if avg_loss == 0.0 {
            rsi[period] = 100.0;
        } else {
            let rs = avg_gain / avg_loss;
            rsi[period] = 100.0 - (100.0 / (1.0 + rs));
        }

        // Smoothed (Wilder's) for remaining values
        for i in (period + 1)..n {
            avg_gain = (avg_gain * (period as f64 - 1.0) + gains[i]) / period as f64;
            avg_loss = (avg_loss * (period as f64 - 1.0) + losses[i]) / period as f64;

            if avg_loss == 0.0 {
                rsi[i] = 100.0;
            } else {
                let rs = avg_gain / avg_loss;
                rsi[i] = 100.0 - (100.0 / (1.0 + rs));
            }
        }

        rsi
    }

    /// Compute Average True Range.
    #[pyo3(signature = (highs, lows, closes, period = 14))]
    fn compute_atr(
        &self,
        highs: Vec<f64>,
        lows: Vec<f64>,
        closes: Vec<f64>,
        period: usize,
    ) -> Vec<f64> {
        let n = highs.len();
        if n < 2 || n != lows.len() || n != closes.len() {
            return vec![f64::NAN; n];
        }

        let mut tr = vec![0.0_f64; n];
        tr[0] = highs[0] - lows[0];

        for i in 1..n {
            let hl = highs[i] - lows[i];
            let hc = (highs[i] - closes[i - 1]).abs();
            let lc = (lows[i] - closes[i - 1]).abs();
            tr[i] = hl.max(hc).max(lc);
        }

        let mut atr = vec![f64::NAN; n];
        if n >= period {
            // SMA seed
            atr[period - 1] = tr[..period].iter().sum::<f64>() / period as f64;

            // Smoothed
            for i in period..n {
                atr[i] = (atr[i - 1] * (period as f64 - 1.0) + tr[i]) / period as f64;
            }
        }
        atr
    }

    /// Find swing high and swing low indices.
    /// Returns (swing_highs, swing_lows) as lists of indices.
    #[pyo3(signature = (prices, lookback = None))]
    fn find_swing_points(
        &self,
        prices: Vec<f64>,
        lookback: Option<usize>,
    ) -> (Vec<usize>, Vec<usize>) {
        let lb = lookback.unwrap_or(self.lookback);
        let n = prices.len();
        if n < lb * 2 + 1 {
            return (vec![], vec![]);
        }

        let mut highs = Vec::with_capacity(n / lb);
        let mut lows = Vec::with_capacity(n / lb);

        for i in lb..(n - lb) {
            let mut is_high = true;
            let mut is_low = true;

            // Vectorized comparison: check all neighbors
            for j in (i - lb)..i {
                if prices[j] >= prices[i] {
                    is_high = false;
                }
                if prices[j] <= prices[i] {
                    is_low = false;
                }
                if !is_high && !is_low {
                    break;
                }
            }
            if is_high || is_low {
                for j in (i + 1)..=(i + lb) {
                    if prices[j] >= prices[i] {
                        is_high = false;
                    }
                    if prices[j] <= prices[i] {
                        is_low = false;
                    }
                    if !is_high && !is_low {
                        break;
                    }
                }
            }

            if is_high {
                highs.push(i);
            }
            if is_low {
                lows.push(i);
            }
        }

        (highs, lows)
    }

    /// Detect RSI divergence against price.
    /// Returns: "BULLISH_DIVERGENCE", "BEARISH_DIVERGENCE", or "NONE"
    #[pyo3(signature = (prices, rsi))]
    fn detect_divergence(&self, prices: Vec<f64>, rsi: Vec<f64>) -> String {
        if prices.len() != rsi.len() || prices.len() < self.lookback * 2 + 1 {
            return "NONE".to_string();
        }

        let (highs, lows) = self.find_swing_points(prices.clone(), None);

        // Bullish divergence: lower lows in price, higher lows in RSI
        if lows.len() >= 2 {
            let idx1 = lows[lows.len() - 2];
            let idx2 = lows[lows.len() - 1];
            if prices[idx2] < prices[idx1] && rsi[idx2] > rsi[idx1] {
                return "BULLISH_DIVERGENCE".to_string();
            }
        }

        // Bearish divergence: higher highs in price, lower highs in RSI
        if highs.len() >= 2 {
            let idx1 = highs[highs.len() - 2];
            let idx2 = highs[highs.len() - 1];
            if prices[idx2] > prices[idx1] && rsi[idx2] < rsi[idx1] {
                return "BEARISH_DIVERGENCE".to_string();
            }
        }

        "NONE".to_string()
    }

    /// Find nearest support and resistance levels from swing points.
    /// Returns (support, resistance) prices.
    #[pyo3(signature = (prices))]
    fn find_support_resistance(&self, prices: Vec<f64>) -> (f64, f64) {
        if prices.is_empty() {
            return (0.0, 0.0);
        }

        let current = *prices.last().unwrap();
        let (highs, lows) = self.find_swing_points(prices.clone(), None);

        let resistance = highs
            .iter()
            .filter(|&&i| prices[i] > current)
            .map(|&i| prices[i])
            .fold(f64::MAX, f64::min);
        let resistance = if resistance == f64::MAX {
            current * 1.05
        } else {
            resistance
        };

        let support = lows
            .iter()
            .filter(|&&i| prices[i] < current)
            .map(|&i| prices[i])
            .fold(f64::MIN, f64::max);
        let support = if support == f64::MIN {
            current * 0.95
        } else {
            support
        };

        (support, resistance)
    }

    /// Full pattern analysis on OHLCV data.
    /// Returns a Python dict with detected patterns, divergence, S/R levels.
    #[pyo3(signature = (closes, rsi = None))]
    fn analyze<'py>(
        &self,
        py: Python<'py>,
        closes: Vec<f64>,
        rsi: Option<Vec<f64>>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);

        if closes.len() < self.lookback * 2 + 1 {
            dict.set_item("error", "Not enough data")?;
            return Ok(dict);
        }

        let (support, resistance) = self.find_support_resistance(closes.clone());
        let current = *closes.last().unwrap();

        // Divergence
        let divergence = match &rsi {
            Some(r) => self.detect_divergence(closes.clone(), r.clone()),
            None => "NONE".to_string(),
        };

        // Double top/bottom
        let (highs, lows) = self.find_swing_points(closes.clone(), None);
        let mut pattern = "NONE".to_string();

        if highs.len() >= 2 {
            let h1 = closes[highs[highs.len() - 2]];
            let h2 = closes[highs[highs.len() - 1]];
            if (h1 - h2).abs() / h1 < 0.002 {
                pattern = "DOUBLE_TOP".to_string();
            }
        }
        if lows.len() >= 2 && pattern == "NONE" {
            let l1 = closes[lows[lows.len() - 2]];
            let l2 = closes[lows[lows.len() - 1]];
            if (l1 - l2).abs() / l1 < 0.002 {
                pattern = "DOUBLE_BOTTOM".to_string();
            }
        }

        let dist_sup = (current - support) / current * 100.0;
        let dist_res = (resistance - current) / current * 100.0;

        dict.set_item("patterns_detected", pattern)?;
        dict.set_item("divergence", divergence)?;
        dict.set_item("nearest_support", support)?;
        dict.set_item("nearest_resistance", resistance)?;
        dict.set_item("dist_to_support_pct", dist_sup)?;
        dict.set_item("dist_to_resistance_pct", dist_res)?;

        Ok(dict)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_ema_basic() {
        let sp = SignalProcessor::new(5);
        let prices = vec![1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0];
        let ema = sp.compute_ema(prices, 3);
        assert_eq!(ema.len(), 10);
        assert!(ema[2].is_finite()); // SMA seed at index 2
        assert!(ema[9].is_finite());
    }

    #[test]
    fn test_rsi_range() {
        let sp = SignalProcessor::new(5);
        let prices: Vec<f64> = (0..30).map(|i| 100.0 + (i as f64).sin() * 5.0).collect();
        let rsi = sp.compute_rsi(prices, 14);
        for val in &rsi[14..] {
            assert!(*val >= 0.0 && *val <= 100.0, "RSI out of range: {}", val);
        }
    }

    #[test]
    fn test_swing_detection() {
        let sp = SignalProcessor::new(2);
        // Clear pattern: low, rise, peak, fall, low
        let prices = vec![1.0, 2.0, 5.0, 8.0, 10.0, 8.0, 5.0, 2.0, 1.0, 3.0, 6.0, 9.0, 7.0];
        let (highs, lows) = sp.find_swing_points(prices, None);
        assert!(!highs.is_empty() || !lows.is_empty());
    }

    #[test]
    fn test_atr() {
        let sp = SignalProcessor::new(5);
        let highs = vec![10.0, 11.0, 12.0, 11.5, 13.0, 12.5, 14.0, 13.5, 15.0, 14.5];
        let lows = vec![9.0, 10.0, 11.0, 10.5, 12.0, 11.5, 13.0, 12.5, 14.0, 13.5];
        let closes = vec![9.5, 10.5, 11.5, 11.0, 12.5, 12.0, 13.5, 13.0, 14.5, 14.0];
        let atr = sp.compute_atr(highs, lows, closes, 5);
        assert!(atr[4].is_finite());
        assert!(atr[4] > 0.0);
    }
}

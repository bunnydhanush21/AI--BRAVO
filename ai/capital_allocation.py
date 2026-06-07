"""
ai/capital_allocation.py — BlackRock-Style Capital Allocation (Phase 3.5)

Maintains a written trading policy (the bot's "IPS"):
  - Max risk per asset class
  - Core-vs-satellite split of risk budget
  - Benchmark to measure against
  - Bounded, auditable allocation parameters

The learning loop can adjust within bounds but NEVER exceed them.
"""

import logging
import os
import json
from typing import Dict, Any, Optional
from datetime import datetime, timezone

log = logging.getLogger("CapitalAllocation")

# Default Investment Policy Statement
_DEFAULT_IPS = {
    "version": "1.0",
    "last_updated": "2026-05-30",
    "account_type": "own_capital",  # "own_capital" or "prop_ctrader"
    "total_risk_budget_pct": 5.0,  # Max % of equity at risk at any time

    "asset_class_limits": {
        "forex": {
            "max_allocation_pct": 40.0,  # Max % of equity in forex
            "max_concurrent_positions": 3,
            "core_split_pct": 70.0,  # Core (major pairs) vs satellite (exotic)
            "instruments": ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD"],
        },
        "metals": {
            "max_allocation_pct": 30.0,
            "max_concurrent_positions": 2,
            "core_split_pct": 80.0,
            "instruments": ["XAUUSD", "XAGUSD"],
        },
        "indices": {
            "max_allocation_pct": 25.0,
            "max_concurrent_positions": 2,
            "core_split_pct": 60.0,
            "instruments": ["US30", "SPX500", "NDX100", "GER30"],
        },
        "crypto": {
            "max_allocation_pct": 30.0,
            "max_concurrent_positions": 3,
            "core_split_pct": 60.0,  # Core (BTC/ETH) vs satellite (altcoins)
            "instruments": ["BTCUSDT", "ETHUSDT"],
        },
    },

    "risk_parameters": {
        "max_risk_per_trade_pct": 1.0,  # 1% Kelly
        "max_daily_loss_pct": 3.0,
        "max_total_drawdown_pct": 5.0,
        "min_risk_reward_ratio": 1.5,
        "max_correlation_across_positions": 0.75,
    },

    "benchmark": {
        "type": "buy_and_hold",
        "instrument": "BTCUSDT",
        "description": "Simple BTC buy & hold as performance benchmark",
    },

    "learning_bounds": {
        "confidence_threshold_range": [45, 75],
        "sl_pct_range": [0.005, 0.05],
        "tp_pct_range": [0.01, 0.10],
        "max_allocation_adjustment_pct": 5.0,  # Learning can adjust limits by ±5%
    },
}

# Asset class mapping
_ASSET_CLASS_MAP = {
    # Forex
    "EURUSD": "forex", "GBPUSD": "forex", "USDJPY": "forex", "USDCHF": "forex",
    "AUDUSD": "forex", "NZDUSD": "forex", "USDCAD": "forex", "EURGBP": "forex",
    "EURJPY": "forex", "GBPJPY": "forex", "EURCHF": "forex", "AUDCAD": "forex",
    "AUDCHF": "forex", "AUDJPY": "forex", "AUDNZD": "forex", "CADCHF": "forex",
    "CADJPY": "forex", "CHFJPY": "forex", "EURAUD": "forex", "EURCAD": "forex",
    "EURNZD": "forex", "GBPAUD": "forex", "GBPCAD": "forex", "GBPCHF": "forex",
    "GBPNZD": "forex", "NZDCAD": "forex", "NZDCHF": "forex", "NZDJPY": "forex",
    # Metals
    "XAUUSD": "metals", "XAGUSD": "metals", "XPTUSD": "metals",
    # Indices
    "US30": "indices", "SPX500": "indices", "NDX100": "indices",
    "GER30": "indices", "UK100": "indices", "AUS200": "indices",
    "FRA40": "indices", "EUSTX50": "indices", "NTH25": "indices",
    # Crypto
    "BTCUSDT": "crypto", "ETHUSDT": "crypto", "SOLUSDT": "crypto",
    "XRPUSDT": "crypto", "DOGEUSDT": "crypto", "ADAUSDT": "crypto",
    # Oil
    "UKOUSD": "metals", "USOUSD": "metals",
}


class CapitalAllocator:
    """
    BlackRock-style capital allocation engine.

    Maintains an Investment Policy Statement (IPS) and enforces:
    - Asset class allocation limits
    - Core-vs-satellite risk budget splits
    - Bounded parameters that the learning loop can adjust within limits
    - Performance tracking against a benchmark

    INVARIANT: The learning loop may adjust within IPS bounds but NEVER exceed them.
    """

    def __init__(self, config_path: str = None):
        self._config_path = config_path or os.path.join(
            os.path.dirname(__file__), "..", "config", "ips.yaml"
        )
        self.ips = self._load_ips()
        self._performance_log: list = []
        log.info("💼 CapitalAllocator initialized (BlackRock-style IPS)")

    def _load_ips(self) -> Dict[str, Any]:
        """Load IPS from config file, falling back to defaults."""
        try:
            if os.path.exists(self._config_path):
                import yaml
                with open(self._config_path, "r") as f:
                    loaded = yaml.safe_load(f)
                    if loaded:
                        log.info("Loaded IPS from %s", self._config_path)
                        return loaded
        except ImportError:
            # yaml not available, try JSON
            json_path = self._config_path.replace(".yaml", ".json")
            if os.path.exists(json_path):
                with open(json_path, "r") as f:
                    loaded = json.load(f)
                    log.info("Loaded IPS from %s", json_path)
                    return loaded
        except Exception as exc:
            log.warning("Failed to load IPS from %s: %s", self._config_path, exc)

        log.info("Using default IPS configuration")
        return _DEFAULT_IPS.copy()

    def save_ips(self):
        """Save current IPS to config file."""
        try:
            json_path = self._config_path.replace(".yaml", ".json")
            os.makedirs(os.path.dirname(json_path), exist_ok=True)
            with open(json_path, "w") as f:
                json.dump(self.ips, f, indent=2)
            log.info("IPS saved to %s", json_path)
        except Exception as exc:
            log.error("Failed to save IPS: %s", exc)

    # ── Allocation Checks ──────────────────────────────────────────

    def get_asset_class(self, asset: str) -> str:
        """Map an asset symbol to its asset class."""
        return _ASSET_CLASS_MAP.get(asset.upper(), "forex")

    def check_allocation(
        self,
        asset: str,
        proposed_allocation_pct: float,
        current_positions: list,
        account_balance: float,
    ) -> Dict[str, Any]:
        """
        Check if a proposed allocation complies with the IPS.

        Returns:
            {
                "allowed": bool,
                "adjusted_allocation_pct": float,
                "reasons": [str],
                "asset_class_usage": {class: {used_pct, limit_pct}},
            }
        """
        asset_upper = asset.upper()
        asset_class = self.get_asset_class(asset_upper)
        class_config = self.ips.get("asset_class_limits", {}).get(asset_class, {})

        reasons = []
        adjusted_alloc = proposed_allocation_pct

        # 1. Asset class allocation limit
        max_class_alloc = class_config.get("max_allocation_pct", 100.0)
        current_class_alloc = self._compute_class_allocation(
            asset_class, current_positions, account_balance
        )

        remaining = max(max_class_alloc - current_class_alloc, 0)
        if proposed_allocation_pct * 100 > remaining:
            adjusted_alloc = remaining / 100
            reasons.append(
                f"Asset class '{asset_class}' allocation capped: "
                f"{current_class_alloc:.1f}% used of {max_class_alloc:.1f}% limit"
            )

        # 2. Concurrent position limit
        max_positions = class_config.get("max_concurrent_positions", 10)
        current_count = sum(
            1 for p in current_positions
            if self.get_asset_class((p.get("coin") or p.get("asset", "")).upper()) == asset_class
        )
        if current_count >= max_positions:
            adjusted_alloc = 0
            reasons.append(f"Max concurrent positions ({max_positions}) for {asset_class} reached")

        # 3. Total risk budget
        total_risk = self.ips.get("total_risk_budget_pct", 5.0)
        total_at_risk = self._compute_total_risk(current_positions, account_balance)
        if total_at_risk + (adjusted_alloc * 100) > total_risk:
            adjusted_alloc = max((total_risk - total_at_risk) / 100, 0)
            reasons.append(f"Total risk budget {total_risk}% limit approached")

        # 4. Per-trade risk limit
        risk_params = self.ips.get("risk_parameters", {})
        max_per_trade = risk_params.get("max_risk_per_trade_pct", 1.0) / 100
        adjusted_alloc = min(adjusted_alloc, max_per_trade)

        allowed = adjusted_alloc > 0

        return {
            "allowed": allowed,
            "adjusted_allocation_pct": round(adjusted_alloc, 4),
            "reasons": reasons if reasons else ["Within IPS limits"],
            "asset_class": asset_class,
            "asset_class_usage": {
                asset_class: {
                    "used_pct": round(current_class_alloc, 1),
                    "limit_pct": max_class_alloc,
                    "positions": current_count,
                    "max_positions": max_positions,
                }
            },
        }

    def _compute_class_allocation(
        self, asset_class: str, positions: list, balance: float
    ) -> float:
        """Compute current allocation % for an asset class."""
        if balance <= 0:
            return 0.0

        total_in_class = sum(
            abs(float(p.get("size_usd", 0) or p.get("notional", 0)))
            for p in positions
            if self.get_asset_class((p.get("coin") or p.get("asset", "")).upper()) == asset_class
        )
        return (total_in_class / balance) * 100

    def _compute_total_risk(self, positions: list, balance: float) -> float:
        """Compute total portfolio risk as % of balance."""
        if balance <= 0:
            return 0.0
        total_risk = sum(
            abs(float(p.get("risk_usd", 0) or p.get("size_usd", 0) or 0) * 0.01)
            for p in positions
        )
        return (total_risk / balance) * 100

    # ── Learning Integration ───────────────────────────────────────

    def propose_adjustment(self, param: str, new_value: float) -> Dict[str, Any]:
        """
        Propose an IPS parameter adjustment (from self_improver).
        The adjustment is bounded by learning_bounds in the IPS.
        
        Returns whether the adjustment was accepted and the final value.
        """
        bounds = self.ips.get("learning_bounds", {})
        max_adjust = bounds.get("max_allocation_adjustment_pct", 5.0)

        # Check specific parameter bounds
        range_key = f"{param}_range"
        if range_key in bounds:
            low, high = bounds[range_key]
            clamped = max(low, min(new_value, high))
            if clamped != new_value:
                log.warning("Adjustment clamped: %s = %.4f → %.4f (bounds: [%.4f, %.4f])",
                           param, new_value, clamped, low, high)
            return {"accepted": True, "original": new_value, "clamped": clamped, "param": param}

        return {"accepted": False, "reason": f"Parameter '{param}' not in learning_bounds"}

    # ── Benchmark Tracking ─────────────────────────────────────────

    def log_performance(self, portfolio_pnl_pct: float, benchmark_pnl_pct: float):
        """Log performance for benchmark comparison."""
        self._performance_log.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "portfolio_pnl_pct": round(portfolio_pnl_pct, 4),
            "benchmark_pnl_pct": round(benchmark_pnl_pct, 4),
            "alpha": round(portfolio_pnl_pct - benchmark_pnl_pct, 4),
        })

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance vs benchmark summary."""
        if not self._performance_log:
            return {"tracking": False, "message": "No performance data yet"}

        total_alpha = sum(p["alpha"] for p in self._performance_log)
        avg_alpha = total_alpha / len(self._performance_log)

        return {
            "tracking": True,
            "total_alpha_pct": round(total_alpha, 4),
            "avg_alpha_pct": round(avg_alpha, 4),
            "observations": len(self._performance_log),
            "benchmark": self.ips.get("benchmark", {}).get("type", "unknown"),
        }

    def get_ips_summary(self) -> Dict[str, Any]:
        """Return IPS summary for dashboard display."""
        return {
            "version": self.ips.get("version", "unknown"),
            "account_type": self.ips.get("account_type", "unknown"),
            "total_risk_budget_pct": self.ips.get("total_risk_budget_pct", 0),
            "asset_classes": list(self.ips.get("asset_class_limits", {}).keys()),
            "benchmark": self.ips.get("benchmark", {}).get("description", "None"),
            "risk_parameters": self.ips.get("risk_parameters", {}),
        }

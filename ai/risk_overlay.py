"""
ai/risk_overlay.py — Bridgewater-Style Risk/Portfolio Overlay (Phase 3.5)

Sits BESIDE PositionSizer, never replacing it.
Can only TIGHTEN — never LOOSEN — what PositionSizer/Equity Monitor allow.

Evaluates before any new entry:
  - Cross-position correlation
  - Net currency/factor exposure
  - Concentration check
  - Fast stress/shock estimate
  - Tail scenario analysis

Output: ExposureVerdict that can VETO or SHRINK an otherwise-valid signal.
"""

import logging
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timezone

log = logging.getLogger("RiskOverlay")


# ── Currency/Factor Exposure Mapping ─────────────────────────────

# Map instruments to their primary factor exposures
_FACTOR_MAP = {
    # USD exposure (positive = long USD, negative = short USD)
    "EURUSD": {"USD": -1, "EUR": 1},
    "GBPUSD": {"USD": -1, "GBP": 1},
    "USDJPY": {"USD": 1, "JPY": -1},
    "USDCHF": {"USD": 1, "CHF": -1},
    "USDCAD": {"USD": 1, "CAD": -1},
    "AUDUSD": {"USD": -1, "AUD": 1},
    "NZDUSD": {"USD": -1, "NZD": 1},
    # Cross pairs
    "EURGBP": {"EUR": 1, "GBP": -1},
    "EURJPY": {"EUR": 1, "JPY": -1},
    "GBPJPY": {"GBP": 1, "JPY": -1},
    # Metals (inversely correlated with USD)
    "XAUUSD": {"USD": -1, "GOLD": 1},
    "XAGUSD": {"USD": -1, "SILVER": 1},
    # Indices (generally risk-on)
    "US30": {"RISK": 1, "USD": 0.3},
    "SPX500": {"RISK": 1, "USD": 0.3},
    "NDX100": {"RISK": 1, "USD": 0.3, "TECH": 1},
    "GER30": {"RISK": 1, "EUR": 0.3},
    "UK100": {"RISK": 1, "GBP": 0.3},
    # Crypto (risk-on, anti-USD)
    "BTCUSDT": {"RISK": 1, "USD": -0.5, "CRYPTO": 1},
    "ETHUSDT": {"RISK": 1, "USD": -0.5, "CRYPTO": 1},
}


@dataclass
class ExposureVerdict:
    """Result of the risk overlay evaluation."""
    action: str  # "ALLOW", "SHRINK", "VETO"
    adjusted_allocation_pct: float  # The allocation after overlay (can only shrink, never grow)
    reasons: List[str]
    risk_score: float  # 0.0 (safe) to 1.0 (extremely risky)
    net_exposure: Dict[str, float]  # Net factor exposures
    concentration_pct: float  # Largest single-instrument allocation
    correlation_warning: bool
    stress_estimate: Dict[str, float]

    def to_dict(self) -> dict:
        return {
            "action": self.action,
            "adjusted_allocation_pct": self.adjusted_allocation_pct,
            "reasons": self.reasons,
            "risk_score": self.risk_score,
            "net_exposure": self.net_exposure,
            "concentration_pct": self.concentration_pct,
            "correlation_warning": self.correlation_warning,
            "stress_estimate": self.stress_estimate,
        }


class RiskOverlay:
    """
    Bridgewater-style Risk/Portfolio Overlay.

    INVARIANT: This module can only TIGHTEN risk. It may never:
      - Increase position size beyond what PositionSizer allows
      - Override Equity Monitor thresholds
      - Disable Safe Mode
      - Modify broker routing

    It CAN:
      - Reduce (shrink) allocation_pct
      - VETO a trade entirely
      - Log warnings about concentration and exposure
    """

    # Thresholds
    MAX_CORRELATION = 0.75  # Correlation threshold for warning
    MAX_CONCENTRATION_PCT = 30.0  # Max % equity in single instrument
    MAX_FACTOR_EXPOSURE = 3.0  # Max net units of a single factor
    STRESS_VETO_THRESHOLD = 0.8  # Risk score above which we VETO

    def __init__(self):
        self._last_verdict: Optional[ExposureVerdict] = None
        log.info("🛡️ RiskOverlay initialized (Bridgewater-style — tighten only)")

    def evaluate(
        self,
        proposed_trade: Dict[str, Any],
        open_positions: List[Dict[str, Any]],
        historical_prices: Dict[str, List[float]] = None,
        account_balance: float = 0.0,
    ) -> ExposureVerdict:
        """
        Evaluate a proposed trade against the current portfolio.

        Args:
            proposed_trade: {asset, action, allocation_pct, sl_pct, ...}
            open_positions: [{coin/asset, side, size_usd, unrealized_pnl, ...}]
            historical_prices: {asset: [price1, price2, ...]} for correlation
            account_balance: Current account balance

        Returns:
            ExposureVerdict with action (ALLOW/SHRINK/VETO) and reasons
        """
        asset = proposed_trade.get("asset", "").upper()
        action = proposed_trade.get("action", "").upper()
        original_alloc = proposed_trade.get("allocation_pct", 0.1)
        adjusted_alloc = original_alloc  # Start with original, only shrink

        reasons = []
        risk_score = 0.0

        # ── 1. Cross-Position Correlation Check ──
        correlation_warning = False
        if historical_prices and asset in historical_prices:
            target_prices = historical_prices[asset]
            if len(target_prices) >= 20:
                for pos in open_positions:
                    open_asset = (pos.get("coin") or pos.get("asset", "")).upper()
                    if open_asset == asset:
                        continue
                    open_prices = historical_prices.get(open_asset, [])
                    if open_prices and len(open_prices) >= 20:
                        min_len = min(len(target_prices), len(open_prices))
                        corr = np.corrcoef(
                            target_prices[-min_len:],
                            open_prices[-min_len:]
                        )[0, 1]

                        if abs(corr) > self.MAX_CORRELATION:
                            correlation_warning = True
                            # Same-direction trades on highly correlated assets = concentration
                            open_side = pos.get("side", "").upper()
                            if (action == "BUY" and open_side == "BUY") or \
                               (action == "SELL" and open_side == "SELL"):
                                risk_score += 0.2
                                adjusted_alloc *= 0.6  # Shrink by 40%
                                reasons.append(
                                    f"High correlation ({corr:.2f}) with {open_asset} "
                                    f"in same direction — allocation reduced 40%"
                                )
                            elif corr > 0.9:
                                risk_score += 0.15
                                adjusted_alloc *= 0.7
                                reasons.append(
                                    f"Very high correlation ({corr:.2f}) with {open_asset}"
                                )

        # ── 2. Net Currency/Factor Exposure ──
        net_exposure = self._compute_net_exposure(asset, action, open_positions)

        for factor, exposure in net_exposure.items():
            if abs(exposure) > self.MAX_FACTOR_EXPOSURE:
                risk_score += 0.15
                adjusted_alloc *= 0.7
                reasons.append(
                    f"Net {factor} exposure {exposure:+.1f} exceeds limit "
                    f"({self.MAX_FACTOR_EXPOSURE}) — allocation reduced 30%"
                )

        # ── 3. Concentration Check ──
        concentration_pct = self._compute_concentration(
            asset, original_alloc, open_positions, account_balance
        )
        if concentration_pct > self.MAX_CONCENTRATION_PCT:
            risk_score += 0.2
            shrink_factor = self.MAX_CONCENTRATION_PCT / concentration_pct
            adjusted_alloc *= shrink_factor
            reasons.append(
                f"Concentration {concentration_pct:.1f}% exceeds {self.MAX_CONCENTRATION_PCT}% limit"
            )

        # ── 4. Fast Stress/Shock Estimate ──
        stress = self._stress_estimate(open_positions, account_balance)
        if stress.get("worst_case_dd_pct", 0) > 5.0:
            risk_score += 0.2
            adjusted_alloc *= 0.5
            reasons.append(
                f"Stress scenario: worst-case drawdown {stress['worst_case_dd_pct']:.1f}%"
            )

        # ── 5. Tail Scenario Analysis ──
        if len(open_positions) >= 4:
            # Many open positions = higher tail risk
            risk_score += 0.1
            reasons.append(f"{len(open_positions)} open positions — elevated tail risk")

        # ── FINAL VERDICT ──

        # Ensure we never LOOSEN (adjusted must be <= original)
        adjusted_alloc = min(adjusted_alloc, original_alloc)

        # Determine action
        if risk_score >= self.STRESS_VETO_THRESHOLD:
            verdict_action = "VETO"
            adjusted_alloc = 0.0
            reasons.append("VETO: Combined risk score exceeds threshold")
        elif adjusted_alloc < original_alloc * 0.5:
            verdict_action = "SHRINK"
            reasons.append(f"SHRINK: Allocation reduced from {original_alloc:.3f} to {adjusted_alloc:.3f}")
        elif adjusted_alloc < original_alloc:
            verdict_action = "SHRINK"
        else:
            verdict_action = "ALLOW"

        verdict = ExposureVerdict(
            action=verdict_action,
            adjusted_allocation_pct=round(adjusted_alloc, 4),
            reasons=reasons,
            risk_score=round(min(risk_score, 1.0), 3),
            net_exposure=net_exposure,
            concentration_pct=round(concentration_pct, 1),
            correlation_warning=correlation_warning,
            stress_estimate=stress,
        )

        self._last_verdict = verdict
        log.info("RiskOverlay verdict: %s (score=%.3f, alloc=%.4f)",
                 verdict_action, risk_score, adjusted_alloc)

        return verdict

    def _compute_net_exposure(
        self,
        proposed_asset: str,
        proposed_action: str,
        open_positions: List[Dict[str, Any]],
    ) -> Dict[str, float]:
        """Compute net factor exposure across all positions + proposed trade."""
        net = {}

        # Add existing positions
        for pos in open_positions:
            asset = (pos.get("coin") or pos.get("asset", "")).upper()
            side = pos.get("side", "BUY").upper()
            size = float(pos.get("size_usd", 0) or pos.get("notional", 1))

            factors = _FACTOR_MAP.get(asset, {})
            direction = 1 if side == "BUY" else -1

            for factor, weight in factors.items():
                net[factor] = net.get(factor, 0) + weight * direction * (size / 1000)

        # Add proposed trade
        factors = _FACTOR_MAP.get(proposed_asset, {})
        direction = 1 if proposed_action == "BUY" else -1
        for factor, weight in factors.items():
            net[factor] = net.get(factor, 0) + weight * direction

        return {k: round(v, 2) for k, v in net.items()}

    def _compute_concentration(
        self,
        proposed_asset: str,
        proposed_alloc: float,
        open_positions: List[Dict[str, Any]],
        account_balance: float,
    ) -> float:
        """Compute concentration % of the proposed + existing in the same asset."""
        if account_balance <= 0:
            return 0.0

        # Sum existing exposure to the proposed asset
        existing_exposure = 0.0
        for pos in open_positions:
            asset = (pos.get("coin") or pos.get("asset", "")).upper()
            if asset == proposed_asset:
                existing_exposure += abs(float(pos.get("size_usd", 0) or pos.get("notional", 0)))

        proposed_usd = account_balance * proposed_alloc
        total_in_asset = existing_exposure + proposed_usd

        return (total_in_asset / account_balance) * 100

    def _stress_estimate(
        self,
        open_positions: List[Dict[str, Any]],
        account_balance: float,
    ) -> Dict[str, float]:
        """Fast stress scenario estimate."""
        if not open_positions or account_balance <= 0:
            return {"worst_case_dd_pct": 0, "stress_pnl_usd": 0, "positions_at_risk": 0}

        total_exposure = sum(
            abs(float(pos.get("size_usd", 0) or pos.get("notional", 0)))
            for pos in open_positions
        )

        # Assume 3-sigma event: ~3% adverse move on total exposure
        stress_move_pct = 0.03
        stress_pnl = total_exposure * stress_move_pct
        worst_case_dd = (stress_pnl / account_balance) * 100 if account_balance > 0 else 0

        return {
            "worst_case_dd_pct": round(worst_case_dd, 2),
            "stress_pnl_usd": round(stress_pnl, 2),
            "total_exposure_usd": round(total_exposure, 2),
            "leverage_ratio": round(total_exposure / account_balance, 2) if account_balance > 0 else 0,
            "positions_at_risk": len(open_positions),
        }

    def get_last_verdict(self) -> Optional[Dict]:
        """Return the last verdict for UI display."""
        if self._last_verdict:
            return self._last_verdict.to_dict()
        return None

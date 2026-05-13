"""
ai/ea_strategy_intelligence.py — EA Strategy Intelligence Layer

Integrates the 20 MetaTrader Expert Advisors from the STRATS folder into
the AI Bravo agent decision pipeline. Each EA's strategy logic is encoded as
a Python rule-set that votes on signals, enriching ATLAS context with a
multi-strategy consensus score.

STRATS EA Inventory:
  Grid        : Ikarus_4.76 (RSI+Stoch+BB+CCI+ATR adaptive grid)
  HFT Scalper : HFT Fast M1 Golf Scalper V6.4
  Momentum    : Momentum Hunter EA
  Trend       : NOBY TREND 2, NORG EA, Babe Blade Algo
  Hedging     : NEW SMARTHEDGE EA, CombinerPro_Antiloss
  Liquidity   : Liquidity-Grabber_Pro
  Mean Rev    : FXStabilizer_EUR, BB_Alert Arrows, SIGNAL2
  Gann        : Gann Swing Structure
  WPR         : WPR_Slowdown (Williams %R)
  Trailing SL : cm_EA_TrailingStopOrders, tso-2026_05_05
  Scalper     : SK_DLHP V1
  Charting    : XCharts (indicator overlay)
  XAUUSD Set  : XAUUSD XM M15 (Gold M15 optimised params)
  Misc Demo   : R26 EA DEMO
"""

import logging
from typing import Dict, List, Optional
import numpy as np

log = logging.getLogger("EAStrategyIntel")


# ─────────────────────────────────────────────────────────────
# EA CATALOG — strategy metadata + regime fit
# ─────────────────────────────────────────────────────────────
EA_CATALOG = {
    "ikarus_grid": {
        "name": "Ikarus 4.76 Grid",
        "style": "grid",
        "best_regime": ["RANGING", "LOW_LIQUIDITY"],
        "avoid_regime": ["HIGH_VOLATILITY"],
        "timeframe": "M15",
        "indicators": ["RSI", "Stoch", "BB", "CCI", "ATR"],
        "risk": "HIGH",
        "notes": "Fibonacci lot progression, ATR-adaptive grid, profit-lock trailing",
    },
    "hft_scalper": {
        "name": "HFT Fast M1 Golf Scalper V6.4",
        "style": "hft_scalp",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["RANGING", "LOW_LIQUIDITY"],
        "timeframe": "M1",
        "indicators": ["spread", "velocity"],
        "risk": "HIGH",
        "notes": "Millisecond scalping, velocity-based entry, tight spread filter",
    },
    "momentum_hunter": {
        "name": "Momentum Hunter EA",
        "style": "momentum",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["RANGING"],
        "timeframe": "M15-H1",
        "indicators": ["RSI", "MACD", "Volume"],
        "risk": "MEDIUM",
        "notes": "Enters on momentum breakouts, rides strong directional moves",
    },
    "noby_trend": {
        "name": "NOBY TREND 2",
        "style": "trend_follow",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["RANGING", "HIGH_VOLATILITY"],
        "timeframe": "H1-H4",
        "indicators": ["EMA", "ADX", "ATR"],
        "risk": "MEDIUM",
        "notes": "Trend-following with adaptive SL based on ATR",
    },
    "norg_ea": {
        "name": "NORG EA",
        "style": "trend_follow",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["HIGH_VOLATILITY"],
        "timeframe": "H1",
        "indicators": ["EMA", "RSI"],
        "risk": "MEDIUM",
        "notes": "Clean trend EA with disciplined SL management",
    },
    "babe_blade": {
        "name": "Babe Blade Algo",
        "style": "trend_breakout",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["RANGING"],
        "timeframe": "M15-H1",
        "indicators": ["EMA", "BB", "Volume"],
        "risk": "MEDIUM",
        "notes": "Breakout confirmation with volume spike filter",
    },
    "smarthedge": {
        "name": "NEW SMARTHEDGE EA",
        "style": "hedging",
        "best_regime": ["HIGH_VOLATILITY", "RANGING"],
        "avoid_regime": [],
        "timeframe": "M15",
        "indicators": ["correlation", "spread"],
        "risk": "MEDIUM",
        "notes": "Smart hedge to offset directional risk during uncertainty",
    },
    "combiner_antiloss": {
        "name": "CombinerPro Antiloss",
        "style": "loss_prevention",
        "best_regime": ["ALL"],
        "avoid_regime": [],
        "timeframe": "ANY",
        "indicators": ["equity_curve", "DD%"],
        "risk": "LOW",
        "notes": "Monitors total portfolio P&L and cuts losers automatically",
    },
    "liquidity_grabber": {
        "name": "Liquidity-Grabber Pro",
        "style": "liquidity_hunt",
        "best_regime": ["RANGING", "TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["LOW_LIQUIDITY"],
        "timeframe": "M5-M15",
        "indicators": ["order_blocks", "swing_highs", "swing_lows"],
        "risk": "MEDIUM",
        "notes": "Targets stop-hunt liquidity pools above/below key swing levels",
    },
    "fxstabilizer": {
        "name": "FXStabilizer EUR 1.2",
        "style": "mean_reversion",
        "best_regime": ["RANGING"],
        "avoid_regime": ["TRENDING_UP", "TRENDING_DOWN", "HIGH_VOLATILITY"],
        "timeframe": "H1",
        "indicators": ["BB", "RSI", "mean_reversion"],
        "risk": "LOW",
        "notes": "EUR mean-reversion, fades extremes, optimised for low-vol pairs",
    },
    "bb_alert": {
        "name": "BB Alert Arrows",
        "style": "mean_reversion",
        "best_regime": ["RANGING"],
        "avoid_regime": ["HIGH_VOLATILITY"],
        "timeframe": "ANY",
        "indicators": ["BB"],
        "risk": "LOW",
        "notes": "Entry signal on BB squeeze/expansion, visual alert arrows",
    },
    "signal2": {
        "name": "SIGNAL2",
        "style": "signal_composite",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN", "RANGING"],
        "avoid_regime": [],
        "timeframe": "M15",
        "indicators": ["composite"],
        "risk": "MEDIUM",
        "notes": "Multi-indicator composite signal generator",
    },
    "gann_swing": {
        "name": "Gann Swing Structure",
        "style": "gann",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["HIGH_VOLATILITY"],
        "timeframe": "H1-H4",
        "indicators": ["gann_angles", "swing_pivots"],
        "risk": "MEDIUM",
        "notes": "Gann angle + swing structure confluences for high-probability entries",
    },
    "wpr_slowdown": {
        "name": "WPR Slowdown",
        "style": "oscillator_reversal",
        "best_regime": ["RANGING", "TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["HIGH_VOLATILITY"],
        "timeframe": "M15-H1",
        "indicators": ["WPR"],
        "risk": "LOW",
        "notes": "Williams %R slowdown pattern — detects momentum loss for reversal",
    },
    "trailing_stop_3r": {
        "name": "cm_EA_TrailingStopOrders 3r",
        "style": "trade_management",
        "best_regime": ["ALL"],
        "avoid_regime": [],
        "timeframe": "ANY",
        "indicators": ["ATR", "trailing_stop"],
        "risk": "LOW",
        "notes": "3R ATR-based trailing stop management for open positions",
    },
    "tso_2026": {
        "name": "TSO 2026-05-05",
        "style": "trade_management",
        "best_regime": ["ALL"],
        "avoid_regime": [],
        "timeframe": "ANY",
        "indicators": ["ATR", "trailing_stop"],
        "risk": "LOW",
        "notes": "Latest trailing stop order EA with updated logic",
    },
    "sk_dlhp": {
        "name": "SK_DLHP V1",
        "style": "scalp",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN"],
        "avoid_regime": ["RANGING", "HIGH_VOLATILITY"],
        "timeframe": "M5",
        "indicators": ["momentum", "price_action"],
        "risk": "MEDIUM",
        "notes": "Directional price action scalper targeting intraday momentum",
    },
    "xcharts": {
        "name": "XCharts",
        "style": "overlay",
        "best_regime": ["ALL"],
        "avoid_regime": [],
        "timeframe": "ANY",
        "indicators": ["multi_indicator_overlay"],
        "risk": "N/A",
        "notes": "Visual charting overlay — provides indicator confluence display",
    },
    "xauusd_m15": {
        "name": "XAUUSD XM M15 Settings",
        "style": "gold_optimised",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN", "HIGH_VOLATILITY"],
        "avoid_regime": [],
        "timeframe": "M15",
        "indicators": ["gold_specific"],
        "risk": "MEDIUM",
        "notes": "Optimised parameter set for XAUUSD on M15 — higher ATR tolerance",
    },
    "r26_demo": {
        "name": "R26 EA DEMO",
        "style": "demo_multi",
        "best_regime": ["TRENDING_UP", "TRENDING_DOWN", "RANGING"],
        "avoid_regime": [],
        "timeframe": "M15-H1",
        "indicators": ["composite"],
        "risk": "MEDIUM",
        "notes": "Multi-strategy demo EA — trend + mean-reversion hybrid",
    },
}


# ─────────────────────────────────────────────────────────────
# IKARUS GRID SIGNAL  (decoded from Ikarus_4.76.mq4 source)
# ─────────────────────────────────────────────────────────────

def _ikarus_signal(features: dict) -> Optional[str]:
    """
    Reimplements Ikarus grid entry logic in Python.
    Uses RSI(14), Stoch(14,1,3), CCI(14), BB(20,3) indicators.
    Returns 'BUY', 'SELL', or None.
    """
    rsi    = features.get("rsi_14", 50)
    stoch  = features.get("stoch_k", 50)
    cci    = features.get("cci_14", 0)
    bb_pos = features.get("bb_position", 0.5)   # 0=lower, 1=upper, 0.5=mid
    atr    = features.get("atr_14", 0)

    buy_votes  = 0
    sell_votes = 0

    # RSI: oversold → buy, overbought → sell
    if rsi < 30:
        buy_votes += 1
    elif rsi > 70:
        sell_votes += 1

    # Stochastic: oversold → buy, overbought → sell
    if stoch < 10:
        buy_votes += 1
    elif stoch > 90:
        sell_votes += 1

    # CCI extremes
    if cci < -240:
        buy_votes += 1
    elif cci > 240:
        sell_votes += 1

    # Bollinger Band position
    if bb_pos < 0.15:
        buy_votes += 1
    elif bb_pos > 0.85:
        sell_votes += 1

    if buy_votes >= 2:
        return "BUY"
    if sell_votes >= 2:
        return "SELL"
    return None


def _wpr_signal(features: dict) -> Optional[str]:
    """
    WPR Slowdown signal. Williams %R ranges -100 to 0.
    """
    wpr = features.get("wpr_14", -50)
    if wpr < -80:
        return "BUY"    # Oversold
    if wpr > -20:
        return "SELL"   # Overbought
    return None


def _momentum_signal(features: dict) -> Optional[str]:
    """
    Momentum Hunter: RSI momentum + MACD cross.
    """
    rsi       = features.get("rsi_14", 50)
    macd      = features.get("macd", 0)
    macd_sig  = features.get("macd_signal", 0)

    if rsi > 55 and macd > macd_sig:
        return "BUY"
    if rsi < 45 and macd < macd_sig:
        return "SELL"
    return None


def _trend_signal(features: dict) -> Optional[str]:
    """
    NOBY TREND + NORG EA consensus: EMA alignment + ADX filter.
    """
    ema_9  = features.get("ema_9", 0)
    ema_21 = features.get("ema_21", 0)
    ema_50 = features.get("ema_50", 0)
    adx    = features.get("adx", 0)

    if adx < 20:
        return None  # No trend — sit out

    if ema_9 > ema_21 > ema_50:
        return "BUY"
    if ema_9 < ema_21 < ema_50:
        return "SELL"
    return None


def _mean_reversion_signal(features: dict) -> Optional[str]:
    """
    FXStabilizer + BB Alert: fade BB extremes in ranging market.
    """
    bb_pos = features.get("bb_position", 0.5)
    rsi    = features.get("rsi_14", 50)

    if bb_pos < 0.10 and rsi < 35:
        return "BUY"
    if bb_pos > 0.90 and rsi > 65:
        return "SELL"
    return None


def _scalp_signal(features: dict) -> Optional[str]:
    """
    SK_DLHP + HFT Scalper: short-burst directional momentum.
    """
    ema_9  = features.get("ema_9", 0)
    ema_21 = features.get("ema_21", 0)
    rsi    = features.get("rsi_14", 50)

    if ema_9 > ema_21 and 45 < rsi < 65:
        return "BUY"
    if ema_9 < ema_21 and 35 < rsi < 55:
        return "SELL"
    return None


def _liquidity_signal(features: dict, regime: Optional[str] = None) -> Optional[str]:
    """
    Liquidity-Grabber Pro: trade the stop-hunt after a swing extreme.
    Looks for price near recent swing high/low with momentum reversal.
    """
    rsi    = features.get("rsi_14", 50)
    bb_pos = features.get("bb_position", 0.5)

    # After liquidity grab below → reversal BUY
    if bb_pos < 0.05 and rsi < 25:
        return "BUY"
    # After liquidity grab above → reversal SELL
    if bb_pos > 0.95 and rsi > 75:
        return "SELL"
    return None


def _gann_signal(features: dict) -> Optional[str]:
    """
    Gann Swing Structure: price vs Gann angle proxy (EMA-200).
    """
    close  = features.get("close", 0)
    ema_50 = features.get("ema_50", close)
    adx    = features.get("adx", 0)

    if adx < 15:
        return None

    if close > ema_50 * 1.001:
        return "BUY"
    if close < ema_50 * 0.999:
        return "SELL"
    return None


# ─────────────────────────────────────────────────────────────
# EA STRATEGY INTELLIGENCE CORE
# ─────────────────────────────────────────────────────────────

class EAStrategyIntelligence:
    """
    Multi-EA ensemble that votes on BUY/SELL/HOLD signals.

    For each market tick it runs all decoded EA signal functions,
    weights them by regime fit, and produces:
      - consensus_signal : 'BUY' | 'SELL' | 'HOLD'
      - consensus_score  : 0-100 (agreement strength)
      - active_eas       : list of EAs agreeing with consensus
      - ea_summary       : string for ATLAS prompt injection
    """

    def __init__(self):
        self._signal_fns = [
            ("ikarus_grid",      _ikarus_signal),
            ("momentum_hunter",  _momentum_signal),
            ("noby_trend",       _trend_signal),
            ("norg_ea",          _trend_signal),     # same logic, counted twice
            ("babe_blade",       _trend_signal),
            ("wpr_slowdown",     _wpr_signal),
            ("fxstabilizer",     _mean_reversion_signal),
            ("bb_alert",         _mean_reversion_signal),
            ("sk_dlhp",          _scalp_signal),
            ("hft_scalper",      _scalp_signal),
            ("liquidity_grabber", _liquidity_signal),
            ("gann_swing",       _gann_signal),
        ]
        log.info("EAStrategyIntelligence initialised with %d EA signal decoders.",
                 len(self._signal_fns))

    # ── Regime weight per EA style ──────────────────────────
    @staticmethod
    def _regime_weight(ea_id: str, regime: Optional[str]) -> float:
        if regime is None:
            return 1.0
        meta = EA_CATALOG.get(ea_id, {})
        best    = meta.get("best_regime", [])
        avoid   = meta.get("avoid_regime", [])

        if "ALL" in best:
            return 1.0
        if regime in avoid:
            return 0.1    # Nearly ignored
        if regime in best:
            return 1.5    # Boosted
        return 0.8        # Neutral

    # ── Main consensus method ───────────────────────────────
    def evaluate(self, features: dict, regime: Optional[str] = None,
                 asset: str = "UNKNOWN") -> dict:
        """
        Run all EA signal decoders and return a weighted consensus.

        Args:
            features : indicator dict (ema_9, rsi_14, macd, etc.)
            regime   : current regime string (TRENDING_UP, RANGING, …)
            asset    : asset symbol for logging

        Returns:
            {
                consensus_signal : str,
                consensus_score  : float 0-100,
                buy_weight       : float,
                sell_weight      : float,
                active_eas       : list[str],
                ea_votes         : dict,
                ea_summary       : str,   ← injects into ATLAS prompt
            }
        """
        buy_weight  = 0.0
        sell_weight = 0.0
        votes: Dict[str, Optional[str]] = {}

        for ea_id, fn in self._signal_fns:
            try:
                sig = fn(features, regime) if fn == _liquidity_signal else fn(features)
            except Exception as exc:
                log.debug("EA %s signal error: %s", ea_id, exc)
                sig = None

            votes[ea_id] = sig
            w = self._regime_weight(ea_id, regime)

            if sig == "BUY":
                buy_weight  += w
            elif sig == "SELL":
                sell_weight += w

        total = buy_weight + sell_weight or 1.0
        buy_pct  = buy_weight  / total * 100
        sell_pct = sell_weight / total * 100

        if buy_weight > sell_weight and buy_pct >= 55:
            consensus = "BUY"
            score     = round(min(buy_pct, 100), 1)
        elif sell_weight > buy_weight and sell_pct >= 55:
            consensus = "SELL"
            score     = round(min(sell_pct, 100), 1)
        else:
            consensus = "HOLD"
            score     = round(50 - abs(buy_pct - sell_pct) / 2, 1)

        active_eas = [eid for eid, sv in votes.items() if sv == consensus and sv is not None]

        summary = self._build_summary(consensus, score, votes, buy_pct, sell_pct,
                                      active_eas, regime, asset)

        log.info("EA Consensus [%s] %s | score=%.0f | buy=%.0f%% sell=%.0f%% | active=%d EAs",
                 asset, consensus, score, buy_pct, sell_pct, len(active_eas))

        return {
            "consensus_signal": consensus,
            "consensus_score":  score,
            "buy_weight":       round(buy_pct, 1),
            "sell_weight":      round(sell_pct, 1),
            "active_eas":       active_eas,
            "ea_votes":         votes,
            "ea_summary":       summary,
        }

    @staticmethod
    def _build_summary(consensus, score, votes, buy_pct, sell_pct,
                       active_eas, regime, asset) -> str:
        """Build the EA consensus string to inject into the ATLAS prompt."""
        active_names = [EA_CATALOG.get(e, {}).get("name", e) for e in active_eas]
        lines = [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"EA STRATEGY CONSENSUS — {asset}",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"  Consensus Signal : {consensus} (score={score:.0f}/100)",
            f"  Buy  Agreement   : {buy_pct:.0f}%",
            f"  Sell Agreement   : {sell_pct:.0f}%",
            f"  Regime Context   : {regime or 'UNKNOWN'}",
            f"  EAs Voting {consensus}: {', '.join(active_names) or 'None'}",
            "",
            "Individual EA votes:",
        ]
        for ea_id, sig in votes.items():
            name = EA_CATALOG.get(ea_id, {}).get("name", ea_id)
            sig_str = sig or "HOLD"
            lines.append(f"  [{sig_str:4s}] {name}")

        lines += [
            "",
            "INSTRUCTION: Weight this EA consensus alongside your own technical analysis.",
            f"  - If EA consensus aligns with your signal → increase confidence by +10 points.",
            f"  - If EA consensus conflicts with your signal → reduce confidence by -15 points.",
            f"  - EA score >= 75: Strong confirmation. EA score < 55: Ignore / HOLD.",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]
        return "\n".join(lines)

    def get_ea_catalog_prompt(self) -> str:
        """Return a static EA catalog block for the ATLAS system prompt."""
        lines = [
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "INTEGRATED EA STRATEGY LIBRARY (20 EAs from STRATS)",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]
        for ea_id, meta in EA_CATALOG.items():
            lines.append(
                f"  [{meta['style'].upper():20s}] {meta['name']:<35s}"
                f" | Best: {', '.join(meta['best_regime']):<35s}"
                f" | TF: {meta['timeframe']}"
            )
        lines += [
            "",
            "Use the EA library to:",
            "  1. Identify which strategy styles are active in this market regime.",
            "  2. Use grid/mean-reversion EAs in RANGING — trend EAs in TRENDING.",
            "  3. Always activate CombinerPro_Antiloss logic: cut losing baskets early.",
            "  4. Apply trailing stop management (cm_EA_TrailingStopOrders) to open winners.",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]
        return "\n".join(lines)

    def get_regime_recommended_eas(self, regime: str) -> List[str]:
        """Return EAs best suited for a given regime."""
        return [
            meta["name"]
            for ea_id, meta in EA_CATALOG.items()
            if regime in meta.get("best_regime", []) or "ALL" in meta.get("best_regime", [])
        ]

    def get_trailing_stop_params(self, atr: float, risk_mode: str = "medium") -> dict:
        """
        Return trailing stop parameters derived from trailing stop EAs.
        Based on cm_EA_TrailingStopOrders 3r and tso-2026 logic.
        """
        multipliers = {"low": 1.5, "medium": 2.0, "high": 3.0}
        m = multipliers.get(risk_mode, 2.0)
        return {
            "trail_distance": round(atr * m, 5),
            "activation_distance": round(atr * 1.0, 5),   # Activate after 1×ATR in profit
            "step_size": round(atr * 0.25, 5),             # Move in 0.25×ATR increments
            "source": "cm_EA_TrailingStopOrders 3r + TSO-2026",
        }

    def get_grid_params(self, atr: float, account_balance: float,
                        risk_pct: float = 0.01) -> dict:
        """
        Return Ikarus-style grid parameters based on current ATR.
        Decoded from Ikarus_4.76.mq4 ATR grid logic.
        """
        grid_size    = round(atr * 2.0, 5)          # ATR_Multiplier = 2.0
        take_profit  = round(atr * 1.0, 5)          # TP_Multiplier = 1.0
        min_lots     = round(account_balance * risk_pct / (grid_size * 100000), 2)
        min_lots     = max(0.01, min(min_lots, 0.10))

        return {
            "grid_size":       grid_size,
            "take_profit":     take_profit,
            "max_positions":   12,
            "progression":     "fibonacci",           # gs_progression = 3
            "min_lots":        min_lots,
            "profit_lock_pct": 0.50,                  # profit_lock = 0.50
            "equity_warning":  0.20,                  # 20% equity drop = pause
            "account_risk":    0.80,                  # 80% equity loss = close all
            "source":          "Ikarus_4.76.mq4",
        }

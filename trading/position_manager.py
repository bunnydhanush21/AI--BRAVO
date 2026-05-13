"""
trading/position_manager.py — Smart Position Manager

Handles all open-position lifecycle management:
  - Break-even automation (move SL to entry after 1R profit)
  - Smart trailing stop (ATR-based, ratchets up, NEVER widens)
  - Partial TP (close 50% at 1.5R, let rest run)
  - Floating DD monitoring per position
  - Daily position summary
"""

import logging
import asyncio
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime, timezone

log = logging.getLogger("PositionManager")


@dataclass
class ManagedPosition:
    ticket:       int
    asset:        str
    action:       str        # "BUY" | "SELL"
    entry:        float
    sl:           float
    tp:           float
    lots:         float
    open_time:    float = field(default_factory=time.time)

    # State flags
    be_moved:     bool  = False   # Break-even SL applied
    partial_done: bool  = False   # 50% partial TP taken
    trail_active: bool  = False   # Trailing stop activated
    peak_price:   float = 0.0     # Best price seen (for trailing)

    @property
    def sl_dist(self) -> float:
        return abs(self.entry - self.sl)

    @property
    def r1_price(self) -> float:
        """1R target price."""
        return self.entry + self.sl_dist if self.action == "BUY" else self.entry - self.sl_dist

    @property
    def r15_price(self) -> float:
        """1.5R target price."""
        return self.entry + self.sl_dist * 1.5 if self.action == "BUY" else self.entry - self.sl_dist * 1.5


class PositionManager:
    """
    Monitors and manages all open positions.
    Attach to EventEngine; call manage_all() every cycle.

    RULES (hardcoded, never widen SL):
      1. Break-even: when price hits entry + 1R → move SL to entry + 2 pips
      2. Partial TP: when price hits entry + 1.5R → close 50% of position
      3. Trail: when partial done → trail SL at entry + ATR×1.5 behind price
      4. Never widen SL (strictly enforced)
    """

    TRAIL_ATR_MULT = 1.5
    BE_BUFFER_PIPS = 2       # Move SL 2 pips above entry (covers commission)

    def __init__(self, exchange):
        self.exchange = exchange
        self._positions: Dict[int, ManagedPosition] = {}
        self._daily_closed_pnl: float = 0.0
        log.info("PositionManager initialised")

    # ─────────────────────────────────────────
    # REGISTRATION
    # ─────────────────────────────────────────
    def register(self, ticket: int, asset: str, action: str,
                 entry: float, sl: float, tp: float, lots: float):
        self._positions[ticket] = ManagedPosition(
            ticket=ticket, asset=asset, action=action,
            entry=entry, sl=sl, tp=tp, lots=lots,
            peak_price=entry,
        )
        log.info("📌 Position registered: #%d %s %s entry=%.5f SL=%.5f TP=%.5f",
                 ticket, action, asset, entry, sl, tp)

    def unregister(self, ticket: int, pnl: float = 0.0):
        pos = self._positions.pop(ticket, None)
        if pos:
            self._daily_closed_pnl += pnl
            log.info("📤 Position closed: #%d %s | PnL=%.2f", ticket, pos.asset, pnl)

    # ─────────────────────────────────────────
    # MAIN MANAGE LOOP
    # ─────────────────────────────────────────
    async def manage_all(self, current_prices: Dict[str, float],
                         atr_values: Dict[str, float]):
        """Call every engine cycle with latest prices and ATR values."""
        if not self._positions:
            return

        tasks = [
            self._manage_one(ticket, pos, current_prices, atr_values)
            for ticket, pos in list(self._positions.items())
        ]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _manage_one(self, ticket: int, pos: ManagedPosition,
                          prices: Dict[str, float],
                          atrs:   Dict[str, float]):
        price = prices.get(pos.asset)
        if price is None:
            return

        atr = atrs.get(pos.asset, pos.sl_dist / 2)
        is_buy = pos.action == "BUY"

        # Update peak price
        if is_buy:
            if price > pos.peak_price:
                pos.peak_price = price
        else:
            if price < pos.peak_price or pos.peak_price == pos.entry:
                pos.peak_price = price

        profit_dist = (price - pos.entry) if is_buy else (pos.entry - price)

        # 1. Break-even
        if not pos.be_moved and profit_dist >= pos.sl_dist:
            pip = 0.0001 if price < 50 else 0.01
            new_sl = (pos.entry + self.BE_BUFFER_PIPS * pip) if is_buy \
                else (pos.entry - self.BE_BUFFER_PIPS * pip)
            if await self._modify_sl(ticket, pos, new_sl):
                pos.be_moved = True
                log.info("✅ BE moved: #%d %s SL→%.5f", ticket, pos.asset, new_sl)

        # 2. Partial TP at 1.5R
        if not pos.partial_done and profit_dist >= pos.sl_dist * 1.5:
            partial_lots = round(pos.lots * 0.5, 2)
            if partial_lots >= 0.01:
                ok = await self._close_partial(ticket, pos, partial_lots)
                if ok:
                    pos.partial_done = True
                    pos.lots = round(pos.lots - partial_lots, 2)
                    log.info("💰 Partial TP: #%d %s closed %.2f lots @ %.5f",
                             ticket, pos.asset, partial_lots, price)

        # 3. Trailing stop (after partial taken)
        if pos.partial_done:
            trail_dist = atr * self.TRAIL_ATR_MULT
            if is_buy:
                new_sl = pos.peak_price - trail_dist
                if new_sl > pos.sl:           # only ratchet up, NEVER down
                    if await self._modify_sl(ticket, pos, new_sl):
                        log.debug("📈 Trail up: #%d SL %.5f→%.5f", ticket, pos.sl, new_sl)
                        pos.sl = new_sl
                        pos.trail_active = True
            else:
                new_sl = pos.peak_price + trail_dist
                if new_sl < pos.sl:           # only ratchet down, NEVER up
                    if await self._modify_sl(ticket, pos, new_sl):
                        log.debug("📉 Trail dn: #%d SL %.5f→%.5f", ticket, pos.sl, new_sl)
                        pos.sl = new_sl
                        pos.trail_active = True

    # ─────────────────────────────────────────
    # EXCHANGE ACTIONS
    # ─────────────────────────────────────────
    async def _modify_sl(self, ticket: int, pos: ManagedPosition, new_sl: float) -> bool:
        """Move SL — never widen (strictly enforced here)."""
        is_buy = pos.action == "BUY"
        # Enforce: never widen SL
        if is_buy and new_sl < pos.sl:
            return False
        if not is_buy and new_sl > pos.sl:
            return False
        try:
            await self.exchange.modify_position(ticket, sl=new_sl, tp=pos.tp)
            pos.sl = new_sl
            return True
        except Exception as exc:
            log.error("SL modify failed #%d: %s", ticket, exc)
            return False

    async def _close_partial(self, ticket: int, pos: ManagedPosition,
                             lots: float) -> bool:
        try:
            await self.exchange.close_partial(ticket, lots)
            return True
        except Exception as exc:
            log.error("Partial close failed #%d: %s", ticket, exc)
            return False

    # ─────────────────────────────────────────
    # FLOATING DD MONITOR
    # ─────────────────────────────────────────
    def get_floating_dd(self, prices: Dict[str, float]) -> Dict[str, float]:
        """Return floating loss per position as % of entry value."""
        result = {}
        for ticket, pos in self._positions.items():
            price = prices.get(pos.asset, pos.entry)
            pnl   = (price - pos.entry) if pos.action == "BUY" else (pos.entry - price)
            risk  = pos.sl_dist * pos.lots * 100_000 if pos.entry < 50 else pos.sl_dist * pos.lots
            dd_pct = abs(min(pnl, 0)) / max(pos.entry * pos.lots, 1) * 100
            result[ticket] = round(dd_pct, 3)
        return result

    # ─────────────────────────────────────────
    # SUMMARY
    # ─────────────────────────────────────────
    def get_summary(self, prices: Dict[str, float]) -> dict:
        positions = []
        for ticket, pos in self._positions.items():
            price = prices.get(pos.asset, pos.entry)
            pnl   = (price - pos.entry) if pos.action == "BUY" else (pos.entry - price)
            positions.append({
                "ticket":       ticket,
                "asset":        pos.asset,
                "action":       pos.action,
                "lots":         pos.lots,
                "entry":        round(pos.entry, 5),
                "current":      round(price, 5),
                "sl":           round(pos.sl, 5),
                "tp":           round(pos.tp, 5),
                "float_pnl":   round(pnl * pos.lots * 100_000 if pos.entry < 50 else pnl, 2),
                "be_moved":     pos.be_moved,
                "partial_done": pos.partial_done,
                "trail_active": pos.trail_active,
            })
        return {
            "open_count":       len(self._positions),
            "daily_closed_pnl": round(self._daily_closed_pnl, 2),
            "positions":        positions,
        }

    def reset_daily(self):
        self._daily_closed_pnl = 0.0
        log.info("PositionManager daily stats reset")

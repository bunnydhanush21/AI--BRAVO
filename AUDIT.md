# Phase 0: AUDIT & STABILIZE

## 1. Map vs Reality Verification
- **Brains:** The 4 brains (`macro_brain.py`, `microstructure_brain.py`, `news_brain.py`, `sentiment_brain.py`) were successfully located in `ai/` and wired in `main.py` properly. A duplicate `sentiment_brain.py` existed in `ai_layer/` which has now been removed.
- **Aggregator & Scorer:** Confirmed active and wired inside `main.py`.
- **Self-Improver:** Located `ai/self_improver.py`. It is confirmed to tune the following parameters:
  - `confidence_threshold`
  - `sl_pct_default`
  - `tp_pct_default`
  - `max_allocation_pct`
  - `risk_per_trade_pct`
  - `min_rr_ratio`
  - `max_daily_trades`
  - `streak_pause_threshold`
- **Execution Multiplexer:** Documented as the final router before execution but was missing. It has now been implemented in `use_cases/execution_multiplexer.py` to segregate Crypto/Rust and Forex/cTrader correctly.

## 2. Debris & Crash Hygiene
- **Conflict Markers:** Grepped the entire repository for `<<<<<<<`, `=======`, and `>>>>>>>`. No active merge conflicts exist.
- **Engine Scoping & EA Consensus Crashes:** Analyzed `core/engine.py` and `ai/ea_strategy_intelligence.py`. Validated variables such as `ea_signals` are properly scoped, and wrote two new regression tests (`tests/test_engine_scoping.py` and `tests/test_ea_consensus.py`). These tests now pass successfully.

## 3. Legacy Quarantine
- **Freqtrade:** Surveyed `dashboard/fastapi_server.py`, `trading/trade_history.py`, and `core/ranking_db.py`. Legacy Freqtrade code is fully absent from the active logic loops. `frontend/` is confirmed as the active Next.js interface.

## 4. Dependencies
- **Pinning:** Checked `package-lock.json` and `Cargo.lock` (both present). Pinned `requirements.txt` to exact versions (e.g. `fastapi==0.115.0`) to avoid upstream breakage.

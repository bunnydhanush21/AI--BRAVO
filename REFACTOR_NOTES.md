# AIBravo Refactor Notes

This document summarizes the architectural and file-level changes made during the Antigravity 2.0 refactor (Phases 0 through 3.5), along with rollback steps.

## Phase 0: Audit & Stabilize
- **Files Modified:** `core/engine.py`, `main.py`, `requirements.txt`
- **Changes:** Removed dead Freqtrade dashboard code, cleared git merge conflicts from earlier autonomous agent crashes, pinned dependencies, added SQLite tracking for historical trades.
- **Rollback:** `git checkout HEAD~n core/engine.py main.py`

## Phase 1: Run With Only Keys
- **Files Modified:** `Makefile`, `docker-compose.yml`, `config_loader.py`, `RUN.md`
- **Changes:** Created a single `make setup && make run` pipeline. Implemented graceful degradation if keys are missing (disabling specific data sources or routing to PAPER mode without crashing).
- **Rollback:** Revert `config_loader.py` to its previous strict key-checking version. 

## Phase 2: LLM Resilience
- **Files Modified:** `ai/atlas_agent.py`
- **Changes:** Added a fallback chain (Groq -> Gemini -> OpenAI -> Anthropic) for the `reason()` loop to prevent event-driven latency spikes from crashing the pipeline. Handled context caching.
- **Rollback:** Revert `ai/atlas_agent.py` to single-provider inference.

## Phase 3: Self-Improving Sub-Agents
- **Files Modified:** `ai/subagent_memory.py`, `ai/self_improver.py`, `ai/base_agent.py`, `frontend/src/components/dashboard/AgentVisualizer.tsx`
- **Changes:** 
  - Sub-agents now log every prediction with conviction and horizon to SQLite.
  - An attribution loop scores predictions via Brier scores and isotonic calibration.
  - Mixture-of-Experts weights are dynamically updated based on calibrated accuracy.
- **Rollback:** Disable the attribution loop in `main.py` by removing `asyncio.create_task(self_improver.run_attribution_loop())`.

## Phase 3.5: Institutional Scaffolds & Risk Overlays
- **Files Modified/Created:** 
  - `ai/agents/*/AGENT.md` (Updated all personas)
  - `ai/macro_brain.py`, `ai/microstructure_brain.py`, `ai/news_brain.py`, `ai/sentiment_brain.py` (Added data integrations)
  - `ai/risk_overlay.py` (Bridgewater-style risk check)
  - `ai/pretrade_validator.py` (Wired in the risk overlay)
  - `ai/stat_edge_discovery.py` (Renaissance-style statistical edge engine)
  - `ai/capital_allocation.py`, `config/ips.json` (BlackRock-style IPS config)
- **Changes:** Replaced naive context-gathering with rigorous institutional methodologies. Inserted a tighten-only Risk Overlay that runs correlation and concentration checks before trades. Added a paper-validation-gated statistical edge miner. 
- **Rollback:** 
  - To disable Risk Overlay: Comment out `self._risk_overlay.evaluate()` in `ai/pretrade_validator.py`.
  - To disable Edge Discovery: Remove the ingestion call in `ai/self_improver.py`.

## Global Guardrails
As mandated, none of the learning or edge discovery modules have write-access to the `PositionSizer`, `EquityMonitor`, or `SafeMode` killswitches.

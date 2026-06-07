# Running AI Bravo (One-Command Setup)

This system is designed to boot gracefully into a **paper-trading** state out of the box, without requiring any external keys. It uses a dynamic preflight matrix to degrade gracefully based on what keys you have provided.

## 1. Zero-Key Setup
Simply run the following command to install Python dependencies, compile the high-performance Rust execution core, and fetch the Node modules:
```bash
make setup
```

## 2. Booting
Start the backend AI engine and the Next.js frontend with:
```bash
make run
```
You will see a **Preflight Status Matrix** in the terminal on boot. 
- **LLM Keys Missing?** The core engine will run, brains will stream intelligence, but the final ATLAS decision logic will be temporarily disabled.
- **Exchange Keys Missing?** The execution multiplexer will automatically route trades into an internal **PAPER / SIM** environment.
- **Data Source Keys Missing?** (e.g. News). Those specific brains will run in DEGRADED mode, and their weights will be dynamically lowered.

## 3. Hot Reloading Keys via UI
You do NOT need to restart the engine to activate features. 
1. Open the Dashboard UI (`http://localhost:3000`).
2. Go to Settings -> API Keys.
3. Paste in your LLM key (e.g. Gemini, Anthropic, or OpenAI) or Exchange keys (Bybit, cTrader).
4. Save. The engine will instantly hot-reload, re-evaluating the keys and automatically flipping the components from DEGRADED/PAPER to ACTIVE.

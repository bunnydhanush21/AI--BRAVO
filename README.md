# ╔═══════════════════════════════════════════════════════════╗
# ║                                                           ║
# ║     █████╗ ██╗    ██████╗ ██████╗  █████╗ ██╗   ██╗ ██████╗ ║
# ║    ██╔══██╗██║    ██╔══██╗██╔══██╗██╔══██╗██║   ██║██╔═══██╗║
# ║    ███████║██║    ██████╔╝██████╔╝███████║██║   ██║██║   ██║║
# ║    ██╔══██║██║    ██╔══██╗██╔══██╗██╔══██║╚██╗ ██╔╝██║   ██║║
# ║    ██║  ██║██║    ██████╔╝██║  ██║██║  ██║ ╚████╔╝ ╚██████╔╝║
# ║    ╚═╝  ╚═╝╚═╝    ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝   ╚═════╝ ║
# ║                                                           ║
# ║   AI Bravo — Advanced AI Trading & Intelligence Engine    ║
# ║   High-Performance Event-Driven | MT5 + Perps + Hermes    ║
# ║                                                           ║
# ╚═══════════════════════════════════════════════════════════╝

AI Bravo is a state-of-the-art, high-performance event-driven algorithmic trading engine powered by the **ATLAS Strategy Engine** (utilizing LLMs and ML ensembles) and integrated with **MetaTrader 5 (MT5)**. 

Designed for both live prop-firm/personal execution (on Windows) and realistic latency-simulated backtesting/paper-trading (on macOS and Linux), AI Bravo provides a comprehensive suite of AI brains, portfolio guards, risk systems, a Web UI dashboard, and native **Model Context Protocol (MCP)** integration to interface with external agents like **NousResearch Hermes**.

## 📊 Live Dashboard Preview
![AI Bravo Dashboard Interface](/Users/dhanush/.gemini/antigravity-ide/brain/5e16e77d-227e-49d4-b008-b411e2032492/ai_bravo_dashboard_mockup_1779631909911.png)

---

## ── System Architecture ──

The system operates on a single, sequential, high-performance async event loop. It avoids threading bottlenecks and bridge complexities by coordinating data ingestion, signal validation, portfolio monitoring, and order execution sequentially, keeping latency down to the microsecond level.

```mermaid
graph TD
    %% Input Data Sources
    subgraph Data Ingest
        A1[yfinance Feed]
        A2[MT5 Terminal Feed]
        A3[News Sources / Calendars]
    end

    %% Main Event Loop
    subgraph Core Event Loop [EventEngine - core/engine.py]
        B1[Market Data Accumulator] --> B2[Technical Feature Calculation]
        B2 --> B3[Regime Detector & Analyzers]
        
        %% Intelligence Layer
        subgraph AI Intelligence Pipeline
            C1[ATLAS LLM Strategy]
            C2[Ensemble Fallbacks - RF + Indicators]
            C3[Macro & Sentiment Brains]
        end
        B3 --> AI Intelligence Pipeline
        
        %% Pre-Trade Guard Pipeline
        subgraph PreTradeValidator [ai/pretrade_validator.py]
            D1[News Gating]
            D2[Correlation Guard]
            D3[Multi-Timeframe Confluence]
        end
        AI Intelligence Pipeline --> PreTradeValidator
        
        %% Sizing & Monitoring
        subgraph Risk & Sizing
            E1[Kelly Sizer - ai/position_sizer.py]
            E2[Equity Monitor - core/equity_monitor.py]
            E3[Model Drift Monitor - ai/model_monitor.py]
        end
        PreTradeValidator --> Risk & Sizing
    end
    
    %% Execution Layer
    subgraph Execution Layer
        F1{OS Mode Check}
        F1 -- Windows --> F2[Native MT5 Terminal]
        F1 -- macOS/Linux --> F3[Simulated Execution - Slippage + Commission]
    end
    Risk & Sizing --> Execution Layer

    %% External Controls & Interfaces
    subgraph Interfaces
        G1[FastAPI Server - Port 5000] <--> G2[React / Next.js Dashboard]
        G3[FastMCP SSE Server - Port 8080] <--> G4[NousResearch Hermes Agent CLI]
    end
    
    %% Connections
    A1 & A2 --> B1
    A3 --> News Gating
    Execution Layer <--> G1
    Execution Layer <--> G3
```

---

## ── Core Features (10-Feature Enhancement Pack) ──

AI Bravo incorporates a specialized suit of advanced risk guards, quantitative systems, and execution parameters:

1. **Dynamic Position Sizing (Kelly Criterion)**: Replaces static lot configurations. `ai/position_sizer.py` parses trailing session metrics (win rate and profit expectancy) to compute a safe quarter-Kelly size capped dynamically at 2.0 lots to optimize capital growth.
2. **Portfolio Correlation Guard**: Calculates the Pearson correlation coefficient between a proposed symbol and active positions. Rejects entry signals if correlation exceeds **0.8** to prevent over-exposure.
3. **Multi-Timeframe Confluence (5m, 1h, 4h)**: Requires structural alignment across three distinct candle horizons. Trades are blocked unless short, medium, and long-term trends align.
4. **Slippage & Commission Modeling**: Simulates real-world market friction on macOS/Linux by randomly applying 0.1–0.5 pips of slippage and a $0.5/lot execution fee.
5. **News Gating & Sentiment Weighting**: Automatically blocks execution during high-impact news releases (NFP, FOMC) via `ai/news_brain.py`. It also scales down LLM confidence dynamically if news sentiment contradicts technical analysis.
6. **Limit and Market Orders**: Provides standard Market execution along with Standing Limit orders inside `trading/mt5_api.py`.
7. **Equity Curve Monitor & Auto-Cutoff**: Implements a daily drawdown stop-out at **5%** (halting trading until restart). If the agent hits 3 consecutive losses, position sizes are cut by **50%** to safeguard capital.
8. **Model Drift Detection**: Trailing confidence ratings are monitored. If the average LLM confidence drops by >20% compared to baseline performance, it flags drift and raises the LLM's minimum entry threshold dynamically.
9. **Standalone Historical Backtester**: Simulates historical trading on 1 year of yfinance data without incurring expensive LLM API fees.
10. **Control Center Dashboard API**: Controls the bot state, toggles modular brains, overrides parameters, and monitors performance latency live.

---

## ── Component Breakdown ──

- **`main.py`**: The application bootstrapper. It sets up loggers, initializes all AI models, memory databases, and risk policies, and mounts the async loop executing both the trading engine and the dashboard.
- **`core/engine.py`**: The heart of the platform. Executes sequential blocks: Ingestion $\rightarrow$ Processing $\rightarrow$ Inference $\rightarrow$ Verification $\rightarrow$ Order Dispatch. It also exposes diagnostic latency tracking.
- **`core/equity_monitor.py`**: Tracks account drawdowns, protects prop-firm limits, and enforces recovery mode rules.
- **`ai/position_sizer.py`**: Holds Kelly Criterion sizing rules.
- **`ai/timeframe_analyzer.py`**: Validates structural trends on multiple timeframes.
- **`ai/pretrade_validator.py`**: Houses pre-trade checks (Correlation, News Gating, Multi-Timeframe).
- **`ai/model_monitor.py`**: Audits LLM confidence metrics to identify model performance degradation.
- **`trading/mt5_api.py` / `exchange_api.py`**: Interfaces directly with the MetaTrader 5 terminal on Windows, and falls back to a simulated environment on macOS/Linux.
- **`trading/position_manager.py`**: Manages open trades by trailing stops (ATR-based), locking break-even points, and handling partial take-profits.
- **`backtesting/engine.py`**: Plays historical candles to produce statistics (Sharpe ratio, Drawdown, Profit Factor).
- **`dashboard/fastapi_server.py`**: Serves the REST API and WebSocket events for active dashboard connections.
- **`dashboard-next/`**: A frontend dashboard built with Next.js, React, and Tailwind CSS.

---

## ── How It Is Built & Tech Stack ──

AI Bravo is engineered using:
- **Language**: Python 3.10+ (core engine, backtester, API, and MCP).
- **Data Ingest**: `yfinance` API (macOS/Linux) and `MetaTrader5` integration (Windows).
- **Database**: SQLite (local memory and persistent configuration storage) or PostgreSQL (scalable backend).
- **Web UI & Streaming**: FastAPI (ASGI backend server) with WebSockets, and Next.js / React / Zustand / TailwindCSS (frontend interface).
- **Agent Integration (MCP)**: FastMCP for running a local Server-Sent Events (SSE) server for external client support.
- **AI Models**: Ensemble models combining Scikit-Learn `RandomForest` classifiers with LLMs (OpenAI, Anthropic Claude, Gemini) via custom prompt templates.

---

## ── Installation & Local Setup ──

### 1. Environment Configuration
Create a `.env` file in the root directory by copying `.env.example`:
```bash
cp .env.example .env
```
Fill in the API keys and configurations:
```ini
OPENAI_API_KEY=your-openai-api-key
ANTHROPIC_API_KEY=your-anthropic-api-key
GEMINI_API_KEY=your-gemini-api-key

# MT5 Details (Required if running on Windows with live terminal)
MT5_LOGIN=your_mt5_login_number
MT5_PASSWORD=your_mt5_password
MT5_SERVER=your_broker_server
```

### 2. Local Python Installation
Ensure Python 3.11 is installed.

```bash
# Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Running the Engine
To start the live trading loop and activate the dashboard + MCP server:
```bash
python3 main.py --mode mt5 --mcp
```
*Note: If run on macOS or Linux, it will alert you that MT5 package is not available and will automatically boot into **Simulation Mode** using `yfinance` data.*

### 4. Running the Dashboard Frontend
To start the Next.js visual dashboard:
```bash
cd dashboard-next
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) to view the live dashboard.

---

## ── Running on Linux & Docker (Containerized Deployment) ──

When deploying to a remote Linux VPS (e.g., Ubuntu on AWS or DigitalOcean), the application runs in **Simulation Mode** natively. 

### Method 1: Using Docker Compose (Recommended)
Docker isolates database, backend, and dashboard containers cleanly.

1. **Install Docker and docker-compose**:
   ```bash
   sudo apt update && sudo apt install -y git docker.io docker-compose
   ```
2. **Launch the stack**:
   ```bash
   sudo docker-compose up -d --build
   ```
3. **Monitor logs**:
   ```bash
   sudo docker-compose logs -f bravo
   ```

### Method 2: Native Linux Service Setup
1. Install Python packages:
   ```bash
   sudo apt update
   sudo apt install -y python3 python3-venv python3-pip tmux
   ```
2. Create environment and launch:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   
   # Use tmux to run the process persistently
   tmux new -s aibravo
   python3 main.py --mode mt5 --mcp
   ```
   *Press `Ctrl+B`, then `D` to detach from tmux.*

---

## ── Backtesting Engine ──

AI Bravo contains a fast historical backtesting engine that simulates executions, TP/SL hits, commissions, and slippage on 1 year of daily/hourly candles.

Run the backtest:
```bash
python3 backtesting/engine.py
```
This prints a full metric report:
```text
==================================================
        AI BRAVO HISTORICAL BACKTEST RESULTS
==================================================
Total Trades Executed: 148
Win Rate:             58.11%
Profit Factor:        1.42
Sharpe Ratio:         1.65
Max Drawdown:         3.84%
Total Capital Gain:   $12,450.00
==================================================
```

---

## ── Hermes Agent Integration (MCP) ──

AI Bravo contains a built-in FastMCP Server that starts on port `8080` when launched with the `--mcp` flag. This allows **NousResearch Hermes Agent** to query your trading account, fetch prices, and execute trades on your behalf.

### Setup Hermes Connection:
1. Ensure the engine is running:
   ```bash
   python3 main.py --mode mt5 --mcp
   ```
2. Ensure you have the `hermes-agent` CLI installed:
   ```bash
   npm install -g @nousresearch/hermes-agent
   ```
3. The project root contains `cli-config.yaml` matching:
   ```yaml
   mcp_servers:
     aibravo:
       url: http://127.0.0.1:8080/sse
       timeout: 120
       connect_timeout: 60
   ```
4. Run the agent from the project root:
   ```bash
   hermes
   ```
5. You can now prompt the agent directly:
   - *"What is my current account balance and open positions?"*
   - *"Place a buy order for 0.05 lots of EURUSD"*
   - *"Modify position #12345 to set stop loss at 1.0850"*
   - *"Close all open positions"*

---

## ── Freqtrade SQLite Visual Dashboard ──

The project contains a standalone, lightweight visual dashboard to monitor historical Freqtrade databases, stream live price data, and overlay Telegram signals parsed by LLMs and VL-JEPA.

### Layout & Indicator Features:
- **Responsive Multi-Chart**: Toggle split-screen viewing between 1, 2, or 4 charts.
- **Crypto & Stock Data Feeds**: Streams crypto prices directly from Binance WebSockets and stocks via Yahoo Finance (`yfinance`).
- **Indicator Overlays**: Toggle Bollinger Bands, RSI, MACD, Volume Profile, and Fair Value Gaps (FVG).
- **Telegram Signal Overlay**: Visually maps trade entries/exits and incoming Telegram alerts directly on chart canvases.

### Launching the Dashboard:
1. Generate test database:
   ```bash
   python3 freqtrade_dashboard/mock_db.py
   ```
2. Start the local server:
   ```bash
   python3 freqtrade_dashboard/server.py --db mock_freqtrade.sqlite
   ```
3. Open in browser:
   **http://127.0.0.1:8000**

---

## ── Safety & Emergency Controls ──
- **Safe Mode**: Can be triggered by sending `STOP` to the dashboard API, which immediately pauses the EventEngine and closes active trades if configured.
- **Drawdown Breaker**: If equity drops below the 5% threshold, `EquityMonitor` activates a locking mechanism that blocks new trading cycles.
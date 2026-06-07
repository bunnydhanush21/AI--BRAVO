# AIBravo System Manual & Architecture Guide

Welcome to AIBravo, the institution-grade algorithmic trading platform featuring multi-agent intelligence, Delta Exchange crypto execution, cTrader integration, and Aggressive Growth tracking.

---

## 1. System Architecture & Visual Map

The following map demonstrates how data flows from external sources (Telegram, Exchanges), through the AI brains, and into execution.

```mermaid
graph TD
    %% External Inputs
    subgraph Data Sources
        T[Telegram Signals] --> Ext[Extractor / DB]
        C[cTrader Feed] --> In[Data Ingestion]
        D[Delta Feed] --> In
    end

    %% Intelligence Layer
    subgraph AI Intelligence
        Ext --> TQI[Conviction Engine / TQI]
        In --> ATLAS[ATLAS Multi-Agent Brain]
        ATLAS --> TQI
    end

    %% Execution & Risk
    subgraph Execution & Risk
        TQI -- "S+, S, A" --> RM[Risk Manager]
        TQI -. "B, C (Aggressive Mode)" .-> REJ[Reject]
        RM -- "Dynamic Sizing" --> Exec[Execution Engine]
        Exec --> Router[Execution Multiplexer]
    end

    %% Venues
    subgraph Venues
        Router -- "ETH / Crypto" --> Delta[Delta Exchange]
        Router -- "FX / Metals" --> cTrader[cTrader]
        Router -- "Heavy Crypto" --> Bybit[Bybit Rust Core]
    end

    %% Dashboard
    subgraph Frontend
        Dashboard[Next.js Dashboard]
        Exec --> Dashboard
        TQI --> Dashboard
    end
```

---

## 2. Directory Structure & File Locations

* **`main.py`**: The central entry point. Initializes all engines, AI agents, and starts the system.
* **`core/engine.py`**: The Event Engine. The heartbeat of AIBravo that loops through data, evaluates AI models, and pushes to execution.
* **`ai/`**: The Intelligence folder.
    * `atlas_agent.py`: The core LLM trading strategy.
    * `conviction_engine.py`: Generates the Trade Quality Index (S+ to C) for Aggressive Growth Mode.
* **`use_cases/`**:
    * `risk_manager.py`: Handles drawdowns, hard-stops, and scales lots based on TQI.
    * `execution_engine.py`: Filters trades and applies risk.
    * `execution_multiplexer.py`: Intelligently routes capital between cTrader, Delta, and Bybit.
* **`infrastructure/`**:
    * `delta/client.py`: The custom ultra-low-latency Delta Exchange integration.
    * `ctrader/`: Fix/OpenAPI integrations for standard markets.
* **`telegram/`**:
    * `extractor.py`: Scans VIP signals and extracts them into machine-readable JSON.
* **`src_rust/`**: The ultra-fast Rust core used for extreme low-latency processing and Bybit execution.
* **`frontend/`**: The Next.js dashboard containing React components (e.g., `GrowthPanel.tsx`, `DashboardModule.tsx`).

---

## 3. How to Start the System

To launch the full AIBravo suite, you need to start the backend engine and the frontend dashboard.

**Start the Backend Engine (Terminal 1):**
```bash
cd /Users/dhanush/work/Project\ M5/AIBravo
source .venv/bin/activate
python main.py
```

**Start the Dashboard (Terminal 2):**
```bash
cd /Users/dhanush/work/Project\ M5/AIBravo/frontend
npm run dev
```
*The dashboard will be available at `http://localhost:3000`.*

---

## 4. Credentials & API Setup

AIBravo relies on environment variables stored in the `.env` file at the root of the project.

### Required Exchange APIs:
1. **Delta Exchange (Crypto/ETH):**
   * Go to Delta Exchange -> Settings -> API Keys.
   * Create an API key with Trading permissions.
   * Add to `.env`:
     ```env
     DELTA_API_KEY=your_delta_key
     DELTA_API_SECRET=your_delta_secret
     ```

2. **cTrader (Forex/Metals):**
   * Go to Open API -> Create Application.
   * Add to `.env`:
     ```env
     CTRADER_CLIENT_ID=your_id
     CTRADER_CLIENT_SECRET=your_secret
     ```

### Local LLMs (Ollama) Setup:
AIBravo supports running fully local, uncensored models via Ollama.
1. Download Ollama from `ollama.com`.
2. Open your terminal and run: `ollama run llama3` (or any preferred model).
3. Update your `.env` file to point ATLAS to your local instance:
   ```env
   LLM_PROVIDER=ollama
   LLM_MODEL=llama3
   OLLAMA_HOST=http://localhost:11434
   ```

### Google Gemini / OpenAI:
If you prefer cloud models for maximum reasoning:
* Add `GEMINI_API_KEY=your_key` or `OPENAI_API_KEY=your_key` to the `.env` file and set `LLM_PROVIDER=google` or `openai`.

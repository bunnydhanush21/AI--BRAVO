# AI Bravo - Subscriptions, API Keys, and Running Costs

This document outlines the required AI subscriptions, API keys, and estimated running costs for operating the AI Bravo Trading Agent.

## 1. AI Model Subscriptions & API Keys

The ATLAS agent supports multiple Large Language Model (LLM) providers. You only need **one** primary provider to run the system, though having fallbacks is recommended.

### A. Google Gemini (Recommended - Native Antigravity SDK)
*   **Model:** Gemini 1.5 Pro / Gemini 2.0 Flash
*   **API Key Name:** `GEMINI_API_KEY` or `GOOGLE_API_KEY`
*   **How to get:** Visit [Google AI Studio](https://aistudio.google.com/app/apikey) and create a new project API key.
*   **Cost:** **FREE TIER** available (up to 15 RPM). Pay-as-you-go: ~$3.50 per 1M input tokens.

### B. OpenAI (GPT-4o)
*   **Model:** GPT-4o
*   **API Key Name:** `OPENAI_API_KEY`
*   **How to get:** Visit [OpenAI Developer Platform](https://platform.openai.com/api-keys), add billing, and generate a key.
*   **Cost:** Pay-as-you-go. ~$5.00 per 1M input tokens, $15.00 per 1M output tokens. Expect ~$10-$30/month depending on trading frequency.

### C. Anthropic (Claude 3.5 Sonnet)
*   **Model:** Claude 3.5 Sonnet
*   **API Key Name:** `ANTHROPIC_API_KEY`
*   **How to get:** Visit [Anthropic Console](https://console.anthropic.com/settings/keys), fund your account, and generate a key.
*   **Cost:** ~$3.00 per 1M input tokens, $15.00 per 1M output tokens. Expect ~$10-$30/month.

### D. Groq (Fastest Execution)
*   **Model:** LLaMA 3 70B
*   **API Key Name:** `GROQ_API_KEY`
*   **How to get:** Visit [Groq Cloud Console](https://console.groq.com/keys) and generate an API key.
*   **Cost:** Currently offers a very generous **FREE TIER**. Perfect for rapid technical analysis (used in the fast-path pipeline).

## 2. Infrastructure & Trading Costs

To run the AI Bravo agent 24/7 without interruptions, you need a dedicated trading server and a brokerage account.

### A. VPS (Virtual Private Server) - Essential
*   **Why:** You cannot run the bot on your personal laptop, as it will disconnect when you close the lid or lose Wi-Fi.
*   **Providers:** Vultr, DigitalOcean, AWS EC2, or Contabo.
*   **Requirements:** Windows Server (for MT5 terminal) or Ubuntu (if running MT5 via Wine/Docker), 2+ CPU cores, 4GB+ RAM.
*   **Cost:** ~$10.00 to $25.00 per month.

### B. Prop Firm Challenge or Broker Account
*   **Why:** The MT5 terminal requires an account to connect to live market data and place trades.
*   **Providers:** FTMO, Funding Pips, Topstep, or a personal live broker (e.g., IC Markets, Pepperstone).
*   **Cost:** Personal brokers require your own capital (e.g., $500+). Prop firm challenges cost ~$50 to $500 depending on the funded account size (e.g., $150 for a $10k account).

### C. Telegram API (Optional)
*   **Why:** If you want to use the Telegram Signal Copier or receive mobile alerts.
*   **How to get:** Visit [my.telegram.org](https://my.telegram.org/auth), log in, go to "API development tools", and create an app to get `TG_API_ID` and `TG_API_HASH`.
*   **Cost:** **FREE**.

## 3. Total Estimated Monthly Running Cost

*   **Free Tier Route:** ~$15/month (Vultr VPS + Google Gemini Free API + Groq Free API).
*   **Professional Route:** ~$45/month (Premium VPS + GPT-4o / Claude API usage).

## Setup Instructions
1. Obtain the API keys from your chosen providers.
2. Open the `.env` file in the root directory.
3. Paste the keys (e.g., `GEMINI_API_KEY=AIzaSy...`).
4. Start the engine using `python main.py --mode mt5`.

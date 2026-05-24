# 📘 AI Bravo — Easy User Guide & Manual
> **Your plain-English guide to setting up, running, and chatting with your AI Trading Assistant.**

Welcome to **AI Bravo**! If you are not a programmer or a financial mathematician, don't worry. This guide is written specifically for you. It contains zero confusing jargon, and explains everything you need to know to get started safely.

---

## 🧭 Table of Contents
1. [What is AI Bravo?](#-1-what-is-ai-bravo)
2. [How the System Works (In Plain English)](#-2-how-the-system-works)
3. [Step-by-Step Setup Guide](#-3-step-by-step-setup-guide)
4. [Using the Web Dashboard](#-4-using-the-web-dashboard)
5. [Chatting with Your Bot (Hermes Agent)](#-5-chatting-with-your-bot-hermes-agent)
6. [How AI Bravo Protects Your Money (Safety Rules)](#-6-how-ai-bravo-protects-your-money)
7. [Running a Safe Practice Run (Backtesting)](#-7-running-a-safe-practice-run)
8. [Frequently Asked Questions & Troubleshooting](#-8-frequently-asked-questions--troubleshooting)

---

## 💡 1. What is AI Bravo?

Imagine having a professional trader who:
* 🕒 Watches the markets 24 hours a day, 7 days a week.
* 📰 Reads global financial news the second it is published.
* 🧮 Performs complex mathematical calculations to decide how much money to risk.
* 💬 Takes instructions from you in plain English (e.g., *"How is our account doing?"* or *"Buy a tiny bit of Gold"*).

That is **AI Bravo**. It is an automated software agent that connects your brokerage account (where you keep your funds) to advanced artificial intelligence engines (like ChatGPT or Claude) to help make smart trading decisions.

---

## ⚙️ 2. How the System Works

AI Bravo runs in a continuous loop. Every hour (or whatever interval you choose), it performs the following steps:

```text
 ┌────────────────┐      ┌────────────────┐      ┌────────────────┐      ┌────────────────┐
 │ 1. Read Market │ ---> │ 2. Consult AI  │ ---> │ 3. Safety Check│ ---> │ 4. Place Trade │
 │  Check prices  │      │  Decide buy/   │      │ News, risks,   │      │ Execute order  │
 │  & indicators  │      │  sell/do nothing│     │ correlations   │      │  via broker    │
 └────────────────┘      └────────────────┘      └────────────────┘      └────────────────┘
```

1. **Market Check**: It looks at the latest price charts (EURUSD, Gold, Bitcoin, etc.).
2. **AI Consultation**: It asks the Artificial Intelligence: *"Given this market chart, what should we do?"*
3. **Safety Verification**: Before doing anything, it runs the decision through a strict safety checklist to make sure it doesn't break daily loss rules, conflict with other active trades, or trade right before a high-risk news event.
4. **Execution**: If everything is green, it places the trade in your account.

---

## 🚀 3. Step-by-Step Setup Guide

You don't need to write code to get AI Bravo running. Follow these steps:

### Step A: Configure Your Keys & Broker Account
AI Bravo needs to know how to connect to the internet, talk to the AI, and talk to your broker.
1. Open the file named `.env` in a text editor (like Notepad or TextEdit).
2. Look for these lines and fill in your keys:
   * **`OPENAI_API_KEY`**: Your ChatGPT key (from platform.openai.com).
   * **`ANTHROPIC_API_KEY`**: Your Claude key (from anthropic.com).
3. If you want to connect to a live account:
   * Enter your MetaTrader 5 account login, password, and broker server details.
4. Save the file.

### Step B: Starting the Bot
Open your computer's terminal (Command Prompt on Windows, Terminal on Mac) and run the following command:
```bash
python3 main.py --mode mt5 --mcp
```
> **What this does:**
> * `main.py` starts the bot.
> * `--mode mt5` tells it to connect to your trading terminal.
> * `--mcp` turns on the chat line so you can talk to it later.

*Note: If you run this on a Mac or Linux computer, the bot will say: `"MT5 terminal not detected. Entering Simulation Mode."` This is a **completely safe paper-trading playground** where no real money is used.*

---

## 📊 4. Using the Web Dashboard

Once the bot is running, you can watch it visually.

1. In a separate terminal window, open the dashboard folder:
   ```bash
   cd dashboard-next
   npm run dev
   ```
2. Open your web browser and go to: **`http://localhost:3000`**

### What you can do on the Dashboard:
* **The Master Switch (Start/Stop)**: Click the **Start** button to let the bot trade automatically. Click the **Stop** button to immediately freeze the bot.
* **Brain Toggles**: You can turn off specific modules by clicking their switches. For example, if you want the bot to ignore the news, toggle the "News Brain" switch off.
* **Manual Trades**: Want to buy or sell something yourself? Enter the asset name and lot size, and click **BUY** or **SELL**.
* **Emergency Close**: Click the close button next to any position to exit that trade immediately.

---

## 💬 5. Chatting with Your Bot (Hermes Agent)

Thanks to the Model Context Protocol (MCP), you can chat with your trading bot just like you would text a human assistant. We use a companion app called **Hermes** for this.

### How to use it:
1. Make sure your main bot is running (`python3 main.py --mode mt5 --mcp`).
2. Open a new terminal window in the same folder and type:
   ```bash
   hermes
   ```
3. A chat prompt will appear. You can type requests in plain English:

> 👤 **You**: *How much money is in my account?*
> 🤖 **Hermes**: *Checking... Your current balance is $10,000.50, and you have no open positions.*
>
> 👤 **You**: *Buy 0.05 lots of EURUSD right now.*
> 🤖 **Hermes**: *Order submitted! Placed a BUY order for 0.05 lots of EURUSD. Ticket #748392.*
>
> 👤 **You**: *Set the stop loss for EURUSD to 1.0850.*
> 🤖 **Hermes**: *Updated position #748392. Stop loss set to 1.0850.*
>
> 👤 **You**: *Close all positions immediately.*
> 🤖 **Hermes**: *Closing... Position #748392 has been closed. Your account is now flat.*

---

## 🛡️ 6. How AI Bravo Protects Your Money

Unlike simple trading scripts that can run wild and lose all your money, AI Bravo has built-in safety rules:

* **The 5% Circuit Breaker**: If the bot loses 5% of your account balance in a single day, it automatically stops trading for the day. It will refuse to place new trades until you review it.
* **The "Bad Day" Brake (Recovery Mode)**: If the bot loses 3 trades in a row, it automatically cuts its trade size by **50%**. Once it starts winning again, it slowly returns to normal size.
* **The News Gate**: When major economic events (like inflation reports or unemployment announcements) happen, the markets become chaotic. AI Bravo reads the news calendar and pauses all trading 30 minutes before and after these high-impact events.
* **The Pearson Correlation Guard**: It won't buy multiple currencies that move in lockstep. If you own EURUSD, it won't buy GBPUSD, because if one drops, both usually drop. This spreads out your risk.

---

## 🧪 7. Running a Safe Practice Run (Backtesting)

Before letting the AI use real money, you can replay the past year of market data to see how the system would have performed. This runs in seconds and costs zero API fees.

Run this command:
```bash
python3 backtesting/engine.py
```
**What happens:**
The system downloads the last year of price data, pretends to trade on every candle, applies fees and price slippage, and prints out a report card:
* **Win Rate**: The percentage of trades that made profit (aim for >50%).
* **Max Drawdown**: The worst peak-to-trough drop in account value (lower is better, ideally <10%).
* **Profit Factor**: Total wins divided by total losses (ideally >1.2).

---

## ❓ 8. Frequently Asked Questions & Troubleshooting

### Q: Why does the terminal say "Simulation Mode"?
**A**: If you are running on a Mac or a Linux computer, the official MetaTrader 5 software cannot run directly. AI Bravo automatically switches to Simulation Mode so you can safely test the bot. To trade with real money, you must run this on a Windows computer where MetaTrader 5 is installed, or set up a remote Windows server.

### Q: The dashboard at `http://localhost:3000` is showing a blank screen.
**A**: Make sure you started the backend server first in your other terminal window (`python3 main.py --mode mt5`). The dashboard needs the backend to load its data.

### Q: Can I run this with a Demo Broker account?
**A**: Yes! In fact, we highly recommend running it on a Demo account for at least a week before using live funds. Just enter your Demo account credentials in the `.env` file.

### Q: How do I change how much the bot risks per trade?
**A**: The bot uses the **Kelly Criterion** math formula to figure out trade sizing based on recent performance. If you want to change default trade parameters, they can be configured in the `config_loader.py` file or directly on the Web Dashboard settings.

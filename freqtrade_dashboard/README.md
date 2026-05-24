# Freqtrade SQLite Visual Dashboard — Startup Guide

This directory contains a lightweight, open-source dashboard that visualizes Freqtrade database records (open and closed trades) and plots parsed Telegram signals as markers directly on TradingView-style charts.

---

## ⚡ Quickstart

### Step 1: Initialize the Mock Database (Optional)
To test the dashboard immediately with simulated trades and parsed signal histories, run the database generator script:
```bash
python3 mock_db.py
```
This generates a local SQLite file named `mock_freqtrade.sqlite`.

### Step 2: Start the Dashboard Server
Launch the FastAPI backend, pointing it to your database file:
```bash
python3 server.py --db mock_freqtrade.sqlite
```
*If you want to connect it to your live Freqtrade bot, simply replace `mock_freqtrade.sqlite` with the absolute path to your live database file:*
```bash
python3 server.py --db /path/to/your/freqtrade/user_data/tradesv3.sqlite
```

### Step 3: Open the Dashboard in Your Browser
Open your browser and navigate to:
**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

---

## 📡 Telegram Signal Integration Endpoint
Your existing Telegram signal parsing agent (using LLMs & VL-JEPA) can record new parsed signals directly on the chart by executing an HTTP POST request to:
`http://127.0.0.1:8000/api/signals`

### Request Format:
```json
{
  "symbol": "BTC/USDT",
  "action": "BUY",
  "price": 93250.0,
  "raw_message": "Parsed signal description from VL-JEPA"
}
```
*New signals will instantly update on the chart as bright blue markers.*

import os
import csv
import time
import requests
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class DataCollector:
    def __init__(self, output_dir="data"):
        # Exchange data API endpoint (SDK internal)
        self.base_url = "https://api.hyperliquid.xyz/info"
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def fetch_historical_candles(self, coin: str, resolution: str, start_time: int, end_time: int):
        logging.info(f"Fetching {coin} {resolution} candles from {start_time} to {end_time}")
        payload = {"type": "candleSnapshot", "req": {"coin": coin, "interval": resolution, "startTime": start_time, "endTime": end_time}}
        try:
            response = requests.post(self.base_url, json=payload, headers={"Content-Type": "application/json"})
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logging.error(f"Error fetching candles: {e}")
            return []

    def collect_and_save(self, coin: str, resolution: str, days_back: int = 30):
        end_time = int(time.time() * 1000)
        start_time = end_time - (days_back * 24 * 60 * 60 * 1000)
        chunk_size = 5000 * 60 * 1000 if resolution == "1m" else 5000 * 60 * 60 * 1000
        
        all_candles = []
        current_start = start_time
        while current_start < end_time:
            current_end = min(current_start + chunk_size, end_time)
            candles = self.fetch_historical_candles(coin, resolution, current_start, current_end)
            if not candles: break
            all_candles.extend(candles)
            current_start = current_end + 1
            time.sleep(0.5)
            
        unique_candles = {c['t']: c for c in all_candles}.values()
        sorted_candles = sorted(unique_candles, key=lambda x: x['t'])
        filename = os.path.join(self.output_dir, f"{coin}_{resolution}_historical.csv")
        
        with open(filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['timestamp', 'datetime', 'open', 'high', 'low', 'close', 'volume'])
            for c in sorted_candles:
                dt = datetime.fromtimestamp(c['t'] / 1000.0).strftime('%Y-%m-%d %H:%M:%S')
                writer.writerow([c['t'], dt, c['o'], c['h'], c['l'], c['c'], c['v']])
        logging.info(f"Saved {len(sorted_candles)} candles to {filename}")

if __name__ == "__main__":
    collector = DataCollector(output_dir="data")
    collector.collect_and_save("BTC", "1h", days_back=30)

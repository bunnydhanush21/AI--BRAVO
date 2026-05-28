import subprocess
import time
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [TelegramManager] %(message)s")

services = [
    {"name": "Listener", "cmd": ["python", "telegram/listener.py"]},
    {"name": "Extractor", "cmd": ["python", "telegram/extractor.py"]},
    {"name": "Analyzer", "cmd": ["python", "telegram/analyzer.py"]},
    {"name": "MarketIntel", "cmd": ["python", "telegram/market_intel.py"]}
]

processes = []

def start_all():
    logging.info("Starting Telegram Intelligence Engine...")
    for srv in services:
        p = subprocess.Popen(srv["cmd"])
        processes.append((srv["name"], p))
        logging.info(f"Started {srv['name']} (PID {p.pid})")

def monitor():
    try:
        while True:
            for name, p in processes:
                if p.poll() is not None:
                    logging.warning(f"Service {name} crashed with exit code {p.returncode}")
            time.sleep(10)
    except KeyboardInterrupt:
        logging.info("Shutting down all Telegram services...")
        for name, p in processes:
            p.terminate()

if __name__ == "__main__":
    start_all()
    monitor()

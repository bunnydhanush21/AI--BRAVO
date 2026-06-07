.PHONY: setup run clean

setup:
	@echo "==> Setting up AI Bravo environment..."
	@echo "1. Installing Python dependencies..."
	pip install -r requirements.txt
	@echo "2. Building Rust core..."
	pip install maturin
	cd src_rust && maturin develop --release
	@echo "3. Installing Frontend dependencies..."
	cd frontend && npm install
	@echo "==> Setup complete! You can now use 'make run'."

run:
	@echo "==> Booting AI Bravo in ONE-COMMAND mode..."
	@echo "Starting Next.js Frontend (Dev Server) on port 3000..."
	cd frontend && npm run dev &
	@echo "Starting Python Backend on port 8000..."
	.venv/bin/python main.py

clean:
	@echo "==> Cleaning up build artifacts..."
	rm -rf .venv
	rm -rf src_rust/target
	rm -rf frontend/node_modules
	rm -rf frontend/.next

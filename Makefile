# =============================================================================
# K8s Certinator AI — Makefile
# =============================================================================
# Quick start commands for development and testing.
# Run `make help` to see all available commands.

.PHONY: help install dev start stop backend frontend clean check-node eval eval-custom test

# Minimum Node.js version required
MIN_NODE_VERSION := 20.9.0

# Default target
help:
	@echo "K8s Certinator AI - Development Commands"
	@echo "========================================="
	@echo ""
	@echo "Setup:"
	@echo "  make install     Install all dependencies (backend + frontend)"
	@echo ""
	@echo "Development:"
	@echo "  make dev         Start both backend and frontend (Ctrl+C to stop both)"
	@echo "  make backend     Start backend only"
	@echo "  make frontend    Start frontend only"
	@echo ""
	@echo "Utilities:"
	@echo "  make stop        Stop all running processes"
	@echo "  make clean       Remove virtual environment and node_modules"
	@echo "  make logs        Tail the backend server logs"
	@echo "  make check-node  Verify Node.js version"
	@echo ""
	@echo "Evaluation:"
	@echo "  make eval        Run the full evaluation pipeline"
	@echo "  make eval-custom Run custom evaluators only (no Azure AI SDK)"
	@echo "  make test        Run all unit tests"
	@echo ""
	@echo "Prerequisites:"
	@echo "  - Python 3.10+"
	@echo "  - Node.js 20.9+ and pnpm (run: nvm use)"
	@echo "  - Copy .env.sample to .env and configure (CONTEXT7_API_KEY required)"
	@echo "  - Register at https://context7.com for a CONTEXT7_API_KEY"

# =============================================================================
# Setup
# =============================================================================

install: install-backend install-frontend
	@echo "✓ All dependencies installed!"

install-backend:
	@echo "Installing backend dependencies..."
	@if [ ! -d ".venv" ]; then python3 -m venv .venv; fi
	@.venv/bin/pip install --upgrade pip -q
	@.venv/bin/pip install -r requirements.txt -q
	@echo "✓ Backend dependencies installed"

install-frontend: check-node
	@echo "Installing frontend dependencies..."
	@cd frontend && pnpm install
	@echo "✓ Frontend dependencies installed"

check-node:
	@NODE_VER=$$(node -v 2>/dev/null | sed 's/v//'); \
	if [ -z "$$NODE_VER" ]; then \
		echo "❌ Node.js not found. Install Node.js >= $(MIN_NODE_VERSION)"; \
		echo "   https://nodejs.org/ or use nvm: nvm install $(MIN_NODE_VERSION)"; \
		exit 1; \
	fi; \
	MAJOR=$$(echo $$NODE_VER | cut -d. -f1); \
	MINOR=$$(echo $$NODE_VER | cut -d. -f2); \
	if [ "$$MAJOR" -lt 20 ] || ([ "$$MAJOR" -eq 20 ] && [ "$$MINOR" -lt 9 ]); then \
		echo "❌ Node.js $$NODE_VER is too old. Requires >= $(MIN_NODE_VERSION)"; \
		echo "   Run: nvm use $(MIN_NODE_VERSION)  (or nvm install $(MIN_NODE_VERSION))"; \
		exit 1; \
	fi; \
	echo "✓ Node.js $$NODE_VER"

# =============================================================================
# Development
# =============================================================================

dev: check-node
	@if [ ! -f ".env" ]; then \
		echo "⚠️  Missing .env file. Copy .env.sample to .env and configure it."; \
		exit 1; \
	fi
	@echo "Starting K8s Certinator AI..."
	@echo "Backend:  http://localhost:8000"
	@echo "Frontend: http://localhost:3000"
	@echo ""
	@echo "Press Ctrl+C to stop both services"
	@echo "========================================="
	@trap 'kill 0' INT TERM; \
	(.venv/bin/python src/app.py --agui 2>&1 | tee k8s_certinator_server.log) & \
	(cd frontend && pnpm dev) & \
	(sleep 5 && open http://localhost:3000 2>/dev/null || xdg-open http://localhost:3000 2>/dev/null || true) & \
	wait

# =============================================================================
# Individual Services
# =============================================================================

backend:
	@if [ ! -f ".env" ]; then \
		echo "⚠️  Missing .env file. Copy .env.sample to .env and configure it."; \
		exit 1; \
	fi
	@echo "Starting backend on http://localhost:8000..."
	@.venv/bin/python src/app.py --agui 2>&1 | tee k8s_certinator_server.log

frontend: check-node
	@echo "Starting frontend on http://localhost:3000..."
	@cd frontend && pnpm dev

# =============================================================================
# Utilities
# =============================================================================

stop:
	@echo "Stopping all K8s Certinator processes..."
	@-pkill -f "src/app.py" 2>/dev/null || true
	@-pkill -f "next dev" 2>/dev/null || true
	@-pkill -f "node.*frontend" 2>/dev/null || true
	@echo "✓ All processes stopped"

logs:
	@tail -f k8s_certinator_server.log

clean:
	@echo "Cleaning up..."
	@rm -rf .venv
	@rm -rf frontend/node_modules
	@rm -rf frontend/.next
	@rm -f k8s_certinator_server.log
	@echo "✓ Cleaned up. Run 'make install' to reinstall dependencies."

# =============================================================================
# Evaluation & Testing
# =============================================================================

eval:
	@echo "Running K8s Certinator AI evaluation pipeline..."
	@.venv/bin/python -m evaluations --run

eval-custom:
	@echo "Running custom evaluators only..."
	@.venv/bin/python -m evaluations --run --no-builtin

test:
	@echo "Running unit tests..."
	@.venv/bin/python -m pytest tests/ -v

.PHONY: install install-backend install-frontend install-workbench clean test run-backend run-frontend run-workbench build-frontend build-workbench dev verify-cuda setup-cuda

# Default target
all: install

# Verify CUDA installation (skip on Apple Silicon)
verify-cuda:
	@if [ "$(shell uname -m)" = "arm64" ]; then \
		echo "Running on Apple Silicon - CUDA verification skipped, will use MPS backend"; \
	else \
		echo "Verifying CUDA installation..."; \
		which nvcc > /dev/null || (echo "CUDA toolkit not found. Run 'make setup-cuda' first" && exit 1); \
		nvidia-smi > /dev/null || (echo "NVIDIA driver not found. Install NVIDIA drivers first" && exit 1); \
		echo "CUDA verification passed"; \
	fi

# Setup CUDA environment (skip on Apple Silicon)
setup-cuda:
	@if [ "$(shell uname -m)" = "arm64" ]; then \
		echo "Running on Apple Silicon - CUDA setup skipped, will use MPS backend"; \
	else \
		echo "Setting up CUDA environment..."; \
		echo 'export LD_LIBRARY_PATH=$$HOME/.pyenv/versions/3.11.9/lib/python3.11/site-packages/nvidia/cuda_nvrtc/lib:$$LD_LIBRARY_PATH' >> ~/.bashrc; \
		if [ ! -f "/usr/lib/x86_64-linux-gnu/libnvrtc.so.12" ]; then \
			sudo ln -s $$HOME/.pyenv/versions/3.11.9/lib/python3.11/site-packages/nvidia/cuda_nvrtc/lib/libnvrtc.so.12 /usr/lib/x86_64-linux-gnu/libnvrtc.so.12; \
		fi; \
		source ~/.bashrc; \
		echo "CUDA setup complete. Please restart your terminal."; \
	fi

# Install all dependencies
install: verify-cuda install-backend install-frontend install-workbench

# Install backend dependencies and the package in development mode
install-backend:
	cd backend && pdm install

# Install frontend dependencies
install-frontend:
	cd frontend && pnpm install --frozen-lockfile

# Install workbench dependencies
install-workbench:
	cd workbench && pnpm install --frozen-lockfile

# Clean build artifacts
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf src/*.egg-info/
	rm -rf frontend/build/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

# Run tests
test: test-backend test-frontend test-workbench

test-backend:
	cd backend && pdm run pytest -q

test-frontend:
	cd frontend && pnpm vitest run --silent

test-workbench:
	cd workbench && pnpm vitest run --silent

# Run backend server
run-backend:
	python backend/app.py

# Run frontend development server
run-frontend:
	cd frontend && npm run dev

# Run workbench development server
run-workbench:
	cd workbench && npm run dev

# Build frontend for production
build-frontend:
	cd frontend && npm run build

# Build workbench for production
build-workbench:
	cd workbench && npm run build

# Run both frontend and backend (requires multiple terminal windows)
dev:
	@echo "Starting development servers..."
	@echo "Run 'make run-backend' in one terminal"
	@echo "Run 'make run-frontend' in another terminal"
	@echo "Run 'make run-workbench' in a third terminal"

# Docker build commands
docker-build:
	docker compose build --parallel

# Build with cache
docker-build-cached:
	docker pull avct-backend:latest || true
	docker compose build --parallel

# Push cache
docker-push-cache:
	docker push avct-backend:latest

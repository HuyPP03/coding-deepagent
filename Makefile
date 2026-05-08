.PHONY: help install dev-install run interactive test test-cov lint format clean docker-build docker-run

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install the package with pip
	pip install -e .

dev-install: ## Install with development dependencies
	pip install -e ".[dev]"

run: ## Run the agent with a prompt (usage: make run PROMPT="your prompt")
	python -m agent_os.main $(PROMPT)

interactive: ## Run the agent in interactive mode
	python -m agent_os.main --interactive

test: ## Run all tests
	python -m pytest tests/ -v

test-cov: ## Run tests with coverage report
	python -m pytest tests/ -v --cov=src/agent_os --cov-report=term-missing

lint: ## Lint the codebase with ruff
	python -m ruff check src/ tests/

format: ## Format the codebase with ruff
	python -m ruff format src/ tests/
	python -m ruff check --fix src/ tests/

typecheck: ## Run mypy type checking
	python -m mypy src/agent_os/ --ignore-missing-imports

clean: ## Clean build artifacts and cache
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@rm -rf build/ dist/ .coverage htmlcov/ 2>/dev/null || true
	@echo "Clean complete."

docker-build: ## Build the Docker image
	docker build -t coding-deepagent:latest .

docker-run: ## Run the agent in Docker (interactive)
	docker run -it --rm \
		--env-file .env \
		-v $(PWD)/skills:/app/skills:ro \
		-v $(PWD)/agent_output:/app/agent_output \
		coding-deepagent:latest --interactive

docker-compose-up: ## Start with docker-compose
	docker compose up -d

docker-compose-down: ## Stop docker-compose services
	docker compose down

check: lint test ## Run lint and tests (CI shortcut)
	@echo "All checks passed."

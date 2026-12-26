.PHONY: help install lint format typecheck test test-cards coverage all clean

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Install test and lint dependencies and the Git hook
	git config core.hooksPath .githooks
	uv sync --locked

lint:  ## Run ruff lint and format checks
	uv run --locked ruff check .
	uv run --locked ruff format --check .

format:  ## Format and auto-fix with ruff
	uv run --locked ruff format .
	uv run --locked ruff check . --fix

typecheck:  ## Run mypy
	uv run --locked mypy custom_components/idokep --strict --ignore-missing-imports

test:  ## Run the test suite
	uv run --locked python -m pytest

test-cards:  ## Run the tests of the dashboard cards (Node.js 22.7+)
	node --test tests/cards/*.test.js

coverage:  ## Run tests with coverage (fails below 95%)
	uv run --locked python -m pytest --cov=custom_components.idokep --cov-report=term-missing --cov-report=html

all: lint typecheck coverage test-cards  ## Everything CI runs

clean:  ## Remove generated files
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage coverage.xml htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} +
.PHONY: help install lint format typecheck test coverage all clean

help:  ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Install test and lint dependencies
	python -m pip install -r test-requirements.txt

lint:  ## Run ruff lint and format checks
	ruff check .
	ruff format --check .

format:  ## Format and auto-fix with ruff
	ruff format .
	ruff check . --fix

typecheck:  ## Run mypy
	mypy custom_components/idokep --strict --ignore-missing-imports

test:  ## Run the test suite
	python -m pytest

coverage:  ## Run tests with coverage (fails below 95%)
	python -m pytest --cov=custom_components.idokep --cov-report=term-missing --cov-report=html

all: lint typecheck coverage  ## Everything CI runs

clean:  ## Remove generated files
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage coverage.xml htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} +
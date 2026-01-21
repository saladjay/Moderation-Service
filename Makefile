.PHONY: help install install-dev format lint type-check test test-unit test-integration test-property coverage clean

help:
	@echo "Moderation Service - Development Commands"
	@echo ""
	@echo "install          - Install package with uv"
	@echo "install-dev      - Install package with dev dependencies"
	@echo "format           - Format code with ruff"
	@echo "lint             - Lint code with ruff"
	@echo "type-check       - Type check with mypy"
	@echo "test             - Run all tests"
	@echo "test-unit        - Run unit tests"
	@echo "test-integration - Run integration tests"
	@echo "test-property    - Run property-based tests"
	@echo "coverage         - Run tests with coverage report"
	@echo "clean            - Clean build artifacts"

install:
	uv sync

install-dev:
	uv sync --all-extras

format:
	uv run ruff format .

lint:
	uv run ruff check .

type-check:
	uv run mypy moderation_service

test:
	uv run pytest

test-unit:
	uv run pytest tests/unit -v

test-integration:
	uv run pytest tests/integration -v

test-property:
	uv run pytest tests/property -v

coverage:
	uv run pytest --cov=moderation_service --cov-report=html --cov-report=term

clean:
	rm -rf build dist *.egg-info
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	rm -rf htmlcov .coverage
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

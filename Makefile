.PHONY: help test test-unit test-integration test-cov test-fast test-watch clean install-test lint format

# Default target
help:
	@echo "Zapier Triggers API - Makefile Commands"
	@echo ""
	@echo "Testing:"
	@echo "  make test              - Run all tests"
	@echo "  make test-unit         - Run unit tests only"
	@echo "  make test-integration  - Run integration tests only"
	@echo "  make test-cov          - Run tests with coverage report"
	@echo "  make test-fast         - Run tests excluding slow tests"
	@echo "  make test-watch        - Run tests in watch mode"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint              - Run linters (ruff, mypy)"
	@echo "  make format            - Format code (black, isort)"
	@echo "  make security          - Run security checks (bandit, safety)"
	@echo ""
	@echo "Setup:"
	@echo "  make install-test      - Install test dependencies"
	@echo "  make clean             - Clean up generated files"

# Install test dependencies
install-test:
	pip install -r requirements-test.txt

# Run all tests
test:
	pytest

# Run unit tests only
test-unit:
	pytest -m unit -v

# Run integration tests only
test-integration:
	pytest -m integration -v

# Run tests with coverage
test-cov:
	pytest --cov=app --cov-report=html --cov-report=term-missing --cov-fail-under=80

# Run fast tests (exclude slow tests)
test-fast:
	pytest -m "not slow" -v

# Run tests in watch mode (requires pytest-watch)
test-watch:
	ptw -- -v

# Run tests in parallel
test-parallel:
	pytest -n auto -v

# Run specific test file
test-file:
	@echo "Usage: make test-file FILE=tests/unit/test_models.py"
	pytest $(FILE) -v

# Lint code
lint:
	@echo "Running ruff..."
	ruff check .
	@echo "Running mypy..."
	mypy app --ignore-missing-imports

# Format code
format:
	@echo "Running black..."
	black app tests
	@echo "Running isort..."
	isort app tests

# Security checks
security:
	@echo "Running bandit..."
	bandit -r app -f json -o reports/bandit.json
	@echo "Running safety..."
	safety check --json > reports/safety.json

# Clean up generated files
clean:
	@echo "Cleaning up..."
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf .coverage
	rm -rf reports
	rm -rf .ruff_cache
	rm -rf .mypy_cache
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.coverage" -delete

# Create necessary directories
setup-dirs:
	mkdir -p tests/logs
	mkdir -p reports
	mkdir -p htmlcov

# Run pre-commit checks
pre-commit: format lint test-fast
	@echo "Pre-commit checks passed!"

# CI/CD pipeline simulation
ci: install-test lint test-cov security
	@echo "CI checks completed!"

# Generate test report
test-report:
	pytest --html=reports/test-report.html --self-contained-html

# Run specific test markers
test-aws:
	pytest -m aws -v

test-asyncio:
	pytest -m asyncio -v

# Debug tests (with print statements)
test-debug:
	pytest -v -s --log-cli-level=DEBUG

# Show test collection without running
test-collect:
	pytest --collect-only

# Show available fixtures
test-fixtures:
	pytest --fixtures

# Performance/benchmark tests
test-perf:
	pytest --benchmark-only

# All quality checks
quality: format lint security test-cov
	@echo "All quality checks passed!"

#!/bin/bash

# Quick Test Runner for Zapier Triggers API
# This script provides easy commands to run tests

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

function print_header() {
    echo -e "${BLUE}===================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}===================================================${NC}"
}

function print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

function print_error() {
    echo -e "${RED}✗ $1${NC}"
}

function print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

function show_help() {
    cat << EOF
Zapier Triggers API - Test Runner

Usage: ./run-tests.sh [command]

Commands:
  all              Run all tests (default)
  unit             Run unit tests only
  integration      Run integration tests only
  coverage         Run tests with coverage report
  fast             Run fast tests (exclude slow)
  watch            Run tests in watch mode
  lint             Run code linting
  format           Format code
  install          Install test dependencies
  clean            Clean up generated files
  help             Show this help message

Examples:
  ./run-tests.sh all
  ./run-tests.sh unit
  ./run-tests.sh coverage
  ./run-tests.sh install

EOF
}

function check_dependencies() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is not installed"
        exit 1
    fi

    if ! command -v pip &> /dev/null; then
        print_error "pip is not installed"
        exit 1
    fi
}

function install_dependencies() {
    print_header "Installing Test Dependencies"
    pip install -r requirements-test.txt
    print_success "Dependencies installed successfully"
}

function run_all_tests() {
    print_header "Running All Tests"
    pytest -v
}

function run_unit_tests() {
    print_header "Running Unit Tests"
    pytest -m unit -v
}

function run_integration_tests() {
    print_header "Running Integration Tests"
    pytest -m integration -v
}

function run_with_coverage() {
    print_header "Running Tests with Coverage"
    pytest --cov=app --cov-report=html --cov-report=term-missing
    print_success "Coverage report generated in htmlcov/index.html"
}

function run_fast_tests() {
    print_header "Running Fast Tests"
    pytest -m "not slow" -v
}

function run_watch_mode() {
    print_header "Running Tests in Watch Mode"
    print_warning "Press Ctrl+C to stop"
    if command -v ptw &> /dev/null; then
        ptw -- -v
    else
        print_error "pytest-watch not installed. Install with: pip install pytest-watch"
        exit 1
    fi
}

function run_linting() {
    print_header "Running Code Linting"
    echo "Running ruff..."
    ruff check . || print_warning "Linting issues found"
    echo "Running mypy..."
    mypy app --ignore-missing-imports || print_warning "Type checking issues found"
}

function run_formatting() {
    print_header "Formatting Code"
    echo "Running black..."
    black app tests
    echo "Running isort..."
    isort app tests
    print_success "Code formatted successfully"
}

function clean_files() {
    print_header "Cleaning Up Generated Files"
    rm -rf .pytest_cache
    rm -rf htmlcov
    rm -rf .coverage
    rm -rf .ruff_cache
    rm -rf .mypy_cache
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.pyc" -delete
    find . -type f -name "*.pyo" -delete
    print_success "Cleanup completed"
}

# Main script logic
check_dependencies

COMMAND=${1:-all}

case $COMMAND in
    all)
        run_all_tests
        ;;
    unit)
        run_unit_tests
        ;;
    integration)
        run_integration_tests
        ;;
    coverage|cov)
        run_with_coverage
        ;;
    fast)
        run_fast_tests
        ;;
    watch)
        run_watch_mode
        ;;
    lint)
        run_linting
        ;;
    format|fmt)
        run_formatting
        ;;
    install)
        install_dependencies
        ;;
    clean)
        clean_files
        ;;
    help|-h|--help)
        show_help
        ;;
    *)
        print_error "Unknown command: $COMMAND"
        echo ""
        show_help
        exit 1
        ;;
esac

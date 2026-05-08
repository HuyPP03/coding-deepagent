#!/usr/bin/env bash
# Setup script for Coding DeepAgent OS
# Run: bash scripts/setup.sh

set -euo pipefail

echo "=== Coding DeepAgent OS Setup ==="
echo ""

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $PYTHON_VERSION"

if command -v python3.11 &> /dev/null; then
    PYTHON=python3.11
elif command -v python3 &> /dev/null; then
    PYTHON=python3
else
    echo "Error: Python 3.11+ is required but not found."
    exit 1
fi

PYTHON_MINOR=$($PYTHON -c 'import sys; print(sys.version_info.minor)')
if [ "$PYTHON_MINOR" -lt 11 ] 2>/dev/null; then
    echo "Error: Python 3.11 or newer is required. Found: $PYTHON_VERSION"
    exit 1
fi

echo "Using: $PYTHON"
echo ""

# Create virtual environment
VENV_DIR="${VENV_DIR:-.venv}"
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in $VENV_DIR..."
    $PYTHON -m venv "$VENV_DIR"
    echo "Virtual environment created."
else
    echo "Virtual environment already exists at $VENV_DIR."
fi

# Activate virtual environment
echo "Activating virtual environment..."
# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate"

# Install package
echo ""
echo "Installing Coding DeepAgent OS..."
pip install --upgrade pip setuptools wheel > /dev/null 2>&1
pip install -e ".[dev]"

# Setup .env
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        echo ""
        echo "Created .env from .env.example"
        echo "IMPORTANT: Edit .env and set your OPENAI_API_KEY and OPENAI_BASE_URL"
    else
        echo ""
        echo "Warning: .env.example not found. Create a .env file manually."
    fi
else
    echo ".env file already exists."
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit .env and set your OPENAI_API_KEY"
echo "  2. Run: make interactive"
echo "  3. Or: python scripts/run_agent.py --interactive"
echo ""
echo "Available make targets:"
echo "  make help          - Show all available commands"
echo "  make test          - Run the test suite"
echo "  make lint          - Check code quality"
echo "  make docker-build  - Build Docker image"

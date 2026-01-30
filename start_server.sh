#!/bin/bash
# Ensure we are in the script's directory
cd "$(dirname "$0")"

# Check if venv exists
if [ -d "venv" ]; then
    echo "✅ Using Virtual Environment..."
    ./venv/bin/python3 server.py
else
    echo "⚠️ venv not found. Trying system python..."
    python3 server.py
fi

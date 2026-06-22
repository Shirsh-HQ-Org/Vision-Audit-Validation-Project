#!/bin/bash
# Run the Dataset Review App

set -e

cd "$(dirname "$0")"

# Check if reflex is installed
if ! command -v reflex &> /dev/null; then
    echo "Reflex not found. Installing..."
    pip install reflex
fi

# Initialize if needed
if [ ! -d ".web" ]; then
    echo "Initializing Reflex app..."
    reflex init
fi

# Run the app
echo "Starting Dataset Review App..."
echo "Open http://localhost:3000 in your browser"
reflex run

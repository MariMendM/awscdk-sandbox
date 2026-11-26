#!/bin/bash
set -e #exit immediately if any command returns a non-zero exit status

python3 -m venv .venv
. .venv/bin/activate #WSL
pip install --upgrade pip
pip install -r test_requirements.txt -r ../runtime/requirements.txt -r ../runtime_with_memory/requirements.txt

echo "Setup complete. Run 'source .venv/bin/activate' to start (then deactivate to stop)."
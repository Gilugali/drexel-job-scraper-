#!/bin/bash
set -e

echo "=== Drexel Jobs Bot Setup ==="

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium

# Copy .env template if .env doesn't exist
if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "IMPORTANT: Edit .env with your credentials before running."
fi

echo ""
echo "Setup complete. Next steps:"
echo "  1. Edit .env with your Drexel credentials and email settings"
echo "     (or configure them in the dashboard Settings tab)"
echo "  2. Activate venv:     source .venv/bin/activate"
echo "  3. Start dashboard:   uvicorn api:app --reload --port 8000"
echo "     Then open:         http://localhost:8000"
echo ""
echo "  Optional — run the bot headlessly in parallel:"
echo "  4. Run once:   python main.py"
echo "  5. Run daemon: python main.py --daemon"

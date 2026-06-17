#!/usr/bin/env python3
"""API Server Launcher for Supply Chain Route Optimizer.

Run this to start the REST API server:
    python api_server.py
"""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[0] / "app.py" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from supplychain_route_planner.api import create_api_app
from supplychain_route_planner.sample_data import load_sample_graph

try:
    import uvicorn
except ImportError:
    print("Error: uvicorn not found. Install with: pip install uvicorn")
    sys.exit(1)


def main():
    print("Starting Supply Chain Route Optimizer API...")
    print("Available at: http://localhost:8000")
    print("API Documentation: http://localhost:8000/docs")

    app = create_api_app(load_sample_graph)
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")


if __name__ == "__main__":
    main()

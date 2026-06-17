"""Compatibility launcher for the Streamlit frontend.

The full UI lives in app.py/frontend/streamlit_app_enhanced.py so the project
keeps a clear frontend/backend folder split. This file keeps the simple command
from the README working:

    streamlit run streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path
import runpy


FRONTEND_APP = (
    Path(__file__).resolve().parent
    / "app.py"
    / "frontend"
    / "streamlit_app_enhanced.py"
)


if __name__ == "__main__":
    runpy.run_path(str(FRONTEND_APP), run_name="__main__")

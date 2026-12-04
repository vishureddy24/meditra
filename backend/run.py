"""
Development server entrypoint.
Run from the backend/ directory:

    python run.py
    # or
    uvicorn app.main:app --reload --port 8000
"""

import os
import sys
from pathlib import Path

backend_dir = str(Path(__file__).parent.resolve())
sys.path.insert(0, backend_dir)
os.environ["PYTHONPATH"] = backend_dir

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8080,
        reload=False,
        log_level="info",
    )

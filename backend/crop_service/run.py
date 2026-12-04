"""Run the crop service standalone on port 8001."""
import sys
import os

# Allow running from repo root: python backend/crop_service/run.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "crop_service.main:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info",
    )

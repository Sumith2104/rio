"""Convenience entrypoint forwarding `python run.py` to `python app.py`."""

import os

import uvicorn

from app import app

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8002"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")

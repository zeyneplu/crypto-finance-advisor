"""Configuration read from environment variables (see .env.example)."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DISCLAIMER = (
    "Educational project. Signals are not financial advice; "
    "do not make investment decisions based on them."
)

DEFAULT_DATABASE_PATH = str(BACKEND_DIR / "instance" / "app.db")


def load_config() -> dict:
    return {
        "DATABASE_PATH": os.environ.get("DATABASE_PATH") or DEFAULT_DATABASE_PATH,
        "MARKET_DATA_MODE": os.environ.get("MARKET_DATA_MODE", "live"),
        "CORS_ORIGIN": os.environ.get("CORS_ORIGIN", "http://localhost:5173"),
    }

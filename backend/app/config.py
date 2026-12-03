"""Configuration read from environment variables (see .env.example)."""
import os


def load_config() -> dict:
    return {
        "DATABASE_PATH": os.environ.get("DATABASE_PATH", "backend/instance/app.db"),
        "MARKET_DATA_MODE": os.environ.get("MARKET_DATA_MODE", "live"),
        "CORS_ORIGIN": os.environ.get("CORS_ORIGIN", "http://localhost:5173"),
    }

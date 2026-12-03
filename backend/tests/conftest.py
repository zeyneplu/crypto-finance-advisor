import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "MARKET_DATA_MODE": "fixtures",
            "DATABASE_PATH": str(tmp_path / "test.db"),
        }
    )
    return app.test_client()

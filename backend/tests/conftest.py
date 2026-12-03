import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "MARKET_DATA_MODE": "fixtures"})
    return app.test_client()

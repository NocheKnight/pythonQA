import pytest
from unittest.mock import AsyncMock
from app import crud

@pytest.fixture
def mock_db():
    """Фикстура, предоставляющая заглушку асинхронной сессии БД."""
    return AsyncMock()

@pytest.fixture
def mock_get_product(monkeypatch):
    """
    Мок для функции crud.get_product.
    """
    mock = AsyncMock()
    monkeypatch.setattr(crud, "get_product", mock)
    return mock
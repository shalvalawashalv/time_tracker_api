import asyncio
import sys
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.db.database import engine



@pytest.fixture
async def client(anyio_backend):
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def anyio_backend():
    if sys.platform == "win32":
        return "asyncio", {"loop_factory": asyncio.SelectorEventLoop}
    
    return "asyncio"


@pytest.fixture(autouse=True)
def block_main_db(monkeypatch):
    def deny():
        raise RuntimeError("Используй db_client для работы с БД")

    monkeypatch.setattr(engine.sync_engine, "connect", deny)
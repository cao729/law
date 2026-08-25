"""Test fixtures for LawCloud backend."""
import asyncio
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport


class FakeRedis:
    async def exists(self, key: str) -> int:
        return 0

    async def get(self, key: str):
        return None

    async def setex(self, key: str, ttl: int, value: str) -> bool:
        return True

    async def delete(self, key: str) -> int:
        return 1


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def app():
    from app.main import create_app
    return create_app()


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr("app.core.redis.redis_client", fake)
    monkeypatch.setattr("app.services.auth_service.redis_client", fake)


@pytest_asyncio.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def db():
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        yield session
        await session.rollback()

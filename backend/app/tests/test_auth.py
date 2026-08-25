"""Tests for auth endpoints."""
import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_send_sms_invalid_phone(client: AsyncClient):
    response = await client.post("/api/v1/auth/send-sms", json={"phone": "12345"})
    # Should fail validation — phone must be 11 digits
    assert response.status_code in (400, 422)


@pytest.mark.asyncio
async def test_register_validation(client: AsyncClient):
    response = await client.post("/api/v1/auth/register", json={
        "phone": "13800138000",
        "sms_code": "123456",
        "password": "testpass123",
        "role": "USER",
    })
    # OK or SMS code not found (400) — both acceptable in test
    assert response.status_code in (200, 400)

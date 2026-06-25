"""
Testes básicos da API usando pytest + httpx.
Execute com: pytest tests/
"""
import pytest
from httpx import AsyncClient
from api.main import app


@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

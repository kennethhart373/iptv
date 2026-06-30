import pytest
from httpx import AsyncClient
from app.main import app

@pytest.mark.asyncio
async def test_manifest():
    """Verifies that manifest.json conforms to the Stremio add-on manifest structure."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/manifest.json")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "org.iptvhub"
    assert "tv" in data["types"]
    assert "catalog" in data["resources"]
    assert len(data["catalogs"]) == 2

@pytest.mark.asyncio
async def test_health():
    """Checks FastAPI server liveness probe status."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

import pytest
import httpx
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_manifest():
    """Verifies that manifest.json conforms to the Stremio add-on manifest structure."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/manifest.json")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "org.iptvhub"
    assert "tv" in data["types"]
    assert "catalog" in data["resources"]
    catalog_ids = {catalog["id"] for catalog in data["catalogs"]}
    assert catalog_ids == {
        "iptvhub_philippines",
        "iptvhub_international_english",
        "iptvhub_categories",
        "iptvhub_countries",
    }

@pytest.mark.asyncio
async def test_health():
    """Checks FastAPI server liveness probe status."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

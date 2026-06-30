import pytest

from app.api import catalog


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("catalog_id", "expected"),
    [
        (
            "iptvhub_philippines",
            {"country": "Philippines", "language": None, "excluded_countries": None},
        ),
        (
            "iptvhub_international_english",
            {
                "country": None,
                "language": "English",
                "excluded_countries": ["Philippines"],
            },
        ),
    ],
)
async def test_audience_catalog_filters(monkeypatch, catalog_id, expected):
    captured = {}

    class FakeSearchService:
        def __init__(self, db):
            pass

        async def search_channels(self, **kwargs):
            captured.update(kwargs)
            return []

    monkeypatch.setattr(catalog, "ChannelSearchService", FakeSearchService)

    response = await catalog.handle_catalog("tv", catalog_id, None, object())

    assert response == {"metas": []}
    for key, value in expected.items():
        assert captured[key] == value


@pytest.mark.asyncio
async def test_unknown_catalog_is_empty():
    response = await catalog.handle_catalog("tv", "unknown", None, object())
    assert response == {"metas": []}

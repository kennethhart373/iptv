from fastapi import APIRouter

router = APIRouter()

# Standard categories from IPTV-org
CATEGORIES = [
    "news", "sports", "movies", "music", "entertainment", "kids", "documentary", 
    "animation", "auto", "business", "classic", "comedy", "cooking", "culture", 
    "education", "family", "general", "legislative", "lifestyle", "outdoor", 
    "relax", "religion", "series", "shop", "travel", "weather"
]

# Top countries by channel count to populate the country dropdown
COUNTRIES = [
    "Philippines", "International", "United States", "United Kingdom", "Canada", "Germany",
    "France", "Spain", "Italy", "Brazil", "India", "Argentina", "Mexico", 
    "Australia", "Japan", "China", "South Korea", "Russia", "Turkey", "Ukraine", 
    "Poland", "Netherlands", "Portugal", "Sweden", "Switzerland", "Greece", 
    "Romania", "Indonesia", "Other"
]

@router.get("/manifest.json")
async def get_manifest():
    """
    Serves the Stremio add-on manifest.json detailing properties and capabilities.
    """
    return {
        "id": "org.iptvhub",
        "version": "1.1.0",
        "name": "IPTV Hub",
        "description": "Philippine and English-language international live TV for Stremio and Nuvio.",
        "types": ["tv"],
        "resources": ["catalog", "meta", "stream"],
        "catalogs": [
            {
                "type": "tv",
                "id": "iptvhub_philippines",
                "name": "Philippines Live TV",
                "extra": [
                    {"name": "genre", "isRequired": False},
                    {"name": "search", "isRequired": False},
                    {"name": "skip", "isRequired": False}
                ],
                "genres": CATEGORIES
            },
            {
                "type": "tv",
                "id": "iptvhub_international_english",
                "name": "International English Live TV",
                "extra": [
                    {"name": "genre", "isRequired": False},
                    {"name": "search", "isRequired": False},
                    {"name": "skip", "isRequired": False}
                ],
                "genres": CATEGORIES
            },
            {
                "type": "tv",
                "id": "iptvhub_categories",
                "name": "All Live TV by Category",
                "extra": [
                    {"name": "genre", "isRequired": False},
                    {"name": "search", "isRequired": False},
                    {"name": "skip", "isRequired": False}
                ],
                "genres": CATEGORIES
            },
            {
                "type": "tv",
                "id": "iptvhub_countries",
                "name": "All Live TV by Country",
                "extra": [
                    {"name": "genre", "isRequired": False},
                    {"name": "search", "isRequired": False},
                    {"name": "skip", "isRequired": False}
                ],
                "genres": COUNTRIES
            }
        ],
        "idPrefixes": ["iptv-org", "local", "remote"] # Ensure we handle prefixes
    }

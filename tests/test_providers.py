from app.utils.m3u_parser import parse_m3u
from app.providers.iptv_org import IptvOrgProvider

def test_parse_m3u():
    """Asserts that the custom parser successfully extracts EXTINF tags and VLCOPT options."""
    m3u_content = """#EXTM3U
#EXTINF:-1 tvg-id="cnn" tvg-logo="http://logo.com/cnn.png" group-title="News",CNN News
#EXTVLCOPT:http-user-agent=CNN_UA
#EXTVLCOPT:http-referrer=CNN_REF
http://cnn.stream.url/live.m3u8
"""
    streams = parse_m3u(m3u_content)
    assert len(streams) == 1
    s = streams[0]
    assert s["tvg_id"] == "cnn"
    assert s["logo"] == "http://logo.com/cnn.png"
    assert s["category"] == "News"
    assert s["name"] == "CNN News"
    assert s["url"] == "http://cnn.stream.url/live.m3u8"
    assert s["user_agent"] == "CNN_UA"
    assert s["referrer"] == "CNN_REF"


def test_iptv_org_selects_philippines_and_english_international_streams():
    provider = IptvOrgProvider(
        country_codes=("PH",), international_languages=("eng",)
    )
    channels = provider._normalize_payloads(
        channels=[
            {"id": "Local.ph", "name": "Local", "country": "PH", "categories": ["general"]},
            {"id": "World.us", "name": "World", "country": "US", "categories": ["news"]},
            {"id": "France.fr", "name": "France", "country": "FR", "categories": ["news"]},
            {"id": "Main.uk", "name": "Main", "country": "GB", "categories": []},
        ],
        feeds=[
            {"channel": "Local.ph", "id": "Tagalog", "languages": ["tgl"], "format": "720p"},
            {"channel": "World.us", "id": "English", "languages": ["eng"], "format": "1080p"},
            {"channel": "World.us", "id": "Spanish", "languages": ["spa"], "format": "720p"},
            {"channel": "France.fr", "id": "French", "languages": ["fra"], "format": "720p"},
            {"channel": "Main.uk", "id": "Main", "is_main": True, "languages": ["eng"], "format": "576i"},
        ],
        streams=[
            {"channel": "Local.ph", "feed": "Tagalog", "url": "https://ph/one.m3u8", "quality": "720p"},
            {"channel": "Local.ph", "feed": "Tagalog", "url": "https://ph/two.m3u8", "quality": "1080p"},
            {"channel": "World.us", "feed": "English", "url": "https://us/en.m3u8", "quality": "1080p"},
            {"channel": "World.us", "feed": "Spanish", "url": "https://us/es.m3u8", "quality": "720p"},
            {"channel": "France.fr", "feed": "French", "url": "https://fr/fr.m3u8", "quality": "720p"},
            {"channel": "Main.uk", "feed": None, "url": "https://uk/en.m3u8", "quality": None},
        ],
        countries=[
            {"code": "PH", "name": "Philippines"},
            {"code": "US", "name": "United States"},
            {"code": "GB", "name": "United Kingdom"},
        ],
        languages=[
            {"code": "eng", "name": "English"},
            {"code": "tgl", "name": "Tagalog"},
        ],
    )

    by_id = {channel["id"]: channel for channel in channels}
    assert set(by_id) == {"iptv-org:Local.ph", "iptv-org:World.us", "iptv-org:Main.uk"}
    assert len(by_id["iptv-org:Local.ph"]["streams"]) == 2
    assert by_id["iptv-org:Local.ph"]["resolution"] == "1080p"
    assert [stream["url"] for stream in by_id["iptv-org:World.us"]["streams"]] == [
        "https://us/en.m3u8"
    ]
    assert by_id["iptv-org:Main.uk"]["language"] == "English"

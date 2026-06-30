from app.utils.m3u_parser import parse_m3u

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

from typing import List, Dict, Any

class PlaylistProvider:
    """
    Base class for all playlist providers.
    All providers must implement fetch_channels.
    """
    async def fetch_channels(self) -> List[Dict[str, Any]]:
        """
        Fetch channels and their streams.
        Returns a list of dictionaries with the following structure:
        [
            {
                "id": "channel_unique_id",        # Provider-specific ID
                "name": "Channel Name",
                "country": "US",                  # ISO country code (optional)
                "language": "spa",                # Language name or code (optional)
                "category": "general",            # Category name (optional)
                "logo": "http://...",             # Logo image URL (optional)
                "website": "http://...",          # Website URL (optional)
                "resolution": "1080p",            # Primary stream quality/resolution (optional)
                "streams": [                      # One or more stream URLs
                    {
                        "url": "http://...",
                        "quality": "1080p",       # Stream quality/resolution (optional)
                        "user_agent": "Mozilla...",# Custom user agent (optional)
                        "referrer": "http://..."  # Custom referrer (optional)
                    }
                ]
            }
        ]
        """
        raise NotImplementedError

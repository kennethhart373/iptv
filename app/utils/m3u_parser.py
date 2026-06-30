import re
from typing import List, Dict, Any

def parse_m3u(content: str) -> List[Dict[str, Any]]:
    """
    Parses the content of an M3U file into a list of stream dictionaries.
    Extracted fields:
    - tvg_id: Channel identifier
    - name: Channel display name
    - logo: Logo URL
    - category: Group/Category name
    - url: Stream playback URL
    - user_agent: Custom HTTP User-Agent header (if specified)
    - referrer: Custom HTTP Referrer header (if specified)
    """
    streams = []
    lines = content.splitlines()
    
    current_meta = None
    vlc_opts = {}
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if line.startswith("#EXTM3U"):
            continue
            
        if line.startswith("#EXTINF:"):
            current_meta = {}
            
            # Find all key="value" attributes
            attrs = re.findall(r'([\w-]+)="([^"]*)"', line)
            attr_dict = {k.lower(): v for k, v in attrs}
            
            current_meta["tvg_id"] = attr_dict.get("tvg-id")
            current_meta["logo"] = attr_dict.get("tvg-logo")
            current_meta["category"] = attr_dict.get("group-title")
            
            # Extract inline headers if any
            current_meta["user_agent"] = attr_dict.get("http-user-agent") or attr_dict.get("user-agent")
            current_meta["referrer"] = attr_dict.get("http-referrer") or attr_dict.get("referrer")
            
            # Extract name (everything after the last comma on the #EXTINF line)
            name_parts = line.split(",")
            if len(name_parts) > 1:
                current_meta["name"] = name_parts[-1].strip()
            else:
                current_meta["name"] = "Unknown Channel"
                
            vlc_opts = {}
            
        elif line.startswith("#EXTVLCOPT:"):
            if current_meta is not None:
                opt = line[11:].strip()
                if "=" in opt:
                    k, v = opt.split("=", 1)
                    k = k.lower().strip()
                    v = v.strip()
                    if k in ("http-user-agent", "user-agent"):
                        vlc_opts["user_agent"] = v
                    elif k in ("http-referrer", "referrer"):
                        vlc_opts["referrer"] = v
                        
        elif not line.startswith("#"):
            if current_meta is not None:
                current_meta["url"] = line
                # Apply options from EXTVLCOPT if not set inline in EXTINF attributes
                if not current_meta.get("user_agent") and "user_agent" in vlc_opts:
                    current_meta["user_agent"] = vlc_opts["user_agent"]
                if not current_meta.get("referrer") and "referrer" in vlc_opts:
                    current_meta["referrer"] = vlc_opts["referrer"]
                    
                streams.append(current_meta)
                current_meta = None
                vlc_opts = {}
                
    return streams

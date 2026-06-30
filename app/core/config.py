from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PORT: int = 8000
    DATABASE_URL: str = "sqlite+aiosqlite:///iptv_hub.db"
    UPDATE_INTERVAL_HOURS: int = 24
    HEALTH_INTERVAL_HOURS: int = 6
    ENABLE_EPG: bool = False
    LOG_LEVEL: str = "INFO"
    LOCAL_M3U_PATH: Optional[str] = None
    REMOTE_M3U_URLS: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def remote_m3u_list(self) -> List[str]:
        if not self.REMOTE_M3U_URLS:
            return []
        return [url.strip() for url in self.REMOTE_M3U_URLS.split(",") if url.strip()]

settings = Settings()

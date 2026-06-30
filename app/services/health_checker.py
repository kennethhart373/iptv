import asyncio
import time
from datetime import datetime
import httpx
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger
from typing import List, Dict, Any

from app.database.models import Stream, Health

class HealthCheckerService:
    def __init__(self, db: AsyncSession, concurrency: int = 50, timeout: float = 3.0):
        self.db = db
        self.concurrency = concurrency
        self.timeout = timeout
        self.semaphore = asyncio.Semaphore(concurrency)

    async def check_all_streams(self) -> None:
        """
        Runs stream health checks.
        Pings streams concurrently, aggregates the results, and saves them
        to the database in a single transaction.
        """
        logger.info("Starting stream health checks...")
        
        # 1. Fetch all streams in the database
        stmt = select(Stream)
        res = await self.db.execute(stmt)
        streams = res.scalars().all()
        
        if not streams:
            logger.info("No streams found in the database to check.")
            return
            
        logger.info(f"Pinging {len(streams)} streams with concurrency limit {self.concurrency}...")
        
        # 2. Run pings concurrently (network pings only, no DB operations in parallel)
        tasks = [self._ping_stream(s) for s in streams]
        results = await asyncio.gather(*tasks)
        
        # Filter out any None results (e.g. from invalid stream configurations)
        health_records = [r for r in results if r is not None]
        
        # 3. Bulk save health results in a single transaction
        if health_records:
            logger.info(f"Saving {len(health_records)} health records to the database...")
            try:
                for h_data in health_records:
                    stmt_upsert = sqlite_insert(Health).values(h_data)
                    stmt_upsert = stmt_upsert.on_conflict_do_update(
                        index_elements=["channel_id", "stream_url"],
                        set_={
                            "latency": stmt_upsert.excluded.latency,
                            "http_status": stmt_upsert.excluded.http_status,
                            "online": stmt_upsert.excluded.online,
                            "checked_at": stmt_upsert.excluded.checked_at
                        }
                    )
                    await self.db.execute(stmt_upsert)
                await self.db.commit()
                logger.info(f"Saved health records successfully.")
            except Exception as db_err:
                logger.error(f"Failed to save health check records: {db_err}")
                await self.db.rollback()
        
        online_count = sum(1 for r in health_records if r.get("online"))
        logger.info(f"Health checks complete. Online: {online_count}/{len(streams)}")

    async def _ping_stream(self, stream: Stream) -> Dict[str, Any]:
        """Performs network reachability check on a stream and returns a health data dict."""
        async with self.semaphore:
            headers = {
                "User-Agent": stream.user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            if stream.referrer:
                headers["Referer"] = stream.referrer
                
            online = False
            latency = None
            http_status = None
            
            start_time = time.monotonic()
            
            try:
                async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                    try:
                        # Try HEAD request first to save bandwidth
                        res = await client.head(stream.url, headers=headers)
                        if res.status_code == 405:
                            raise httpx.RequestError("HEAD method not allowed")
                        
                        http_status = res.status_code
                        # Reachable if 2xx/3xx or 401/403 (geo-blocked but host is online)
                        online = res.status_code in range(200, 400) or res.status_code in (401, 403)
                        latency = int((time.monotonic() - start_time) * 1000)
                    except (httpx.RequestError, httpx.HTTPStatusError):
                        # Fallback: GET request headers only (using streaming connection)
                        async with client.stream("GET", stream.url, headers=headers) as res_stream:
                            http_status = res_stream.status_code
                            online = res_stream.status_code in range(200, 400) or res_stream.status_code in (401, 403)
                            latency = int((time.monotonic() - start_time) * 1000)
            except Exception:
                # Failed/Timeout: remains offline
                latency = None
                http_status = 0
                
            return {
                "channel_id": stream.channel_id,
                "stream_url": stream.url,
                "latency": latency,
                "http_status": http_status,
                "online": online,
                "checked_at": datetime.utcnow()
            }

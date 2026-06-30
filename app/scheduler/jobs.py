import asyncio
from loguru import logger
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings
from app.database.session import AsyncSessionLocal
from app.services.playlist import PlaylistService
from app.services.health_checker import HealthCheckerService

scheduler = BackgroundScheduler()

def run_async_job(coro_func):
    """
    Wrapper to execute async functions inside APScheduler's synchronous worker threads.
    Each job run will execute in its own temporary event loop inside the background thread.
    """
    def wrapper(*args, **kwargs):
        try:
            # Check if there is an active loop in the current thread (rare for background threads)
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        if loop.is_running():
            # If the loop is already running, run it as a task
            future = asyncio.run_coroutine_threadsafe(coro_func(*args, **kwargs), loop)
            return future.result()
        else:
            return loop.run_until_complete(coro_func(*args, **kwargs))
    return wrapper

async def sync_playlists_job():
    logger.info("Scheduler: Initializing scheduled playlist sync...")
    async with AsyncSessionLocal() as session:
        service = PlaylistService(session)
        await service.sync_playlists()

async def health_check_job():
    logger.info("Scheduler: Initializing scheduled stream health check...")
    async with AsyncSessionLocal() as session:
        service = HealthCheckerService(session)
        await service.check_all_streams()

def setup_scheduler():
    logger.info("Scheduler: Setting up background scheduler...")
    
    # 1. Add Playlist Sync Job (Runs every N hours, default: 24)
    scheduler.add_job(
        run_async_job(sync_playlists_job),
        IntervalTrigger(hours=settings.UPDATE_INTERVAL_HOURS),
        id="sync_playlists",
        name="IPTV Playlist Sync",
        replace_existing=True
    )
    
    # 2. Add Health Checker Job (Runs every N hours, default: 6)
    scheduler.add_job(
        run_async_job(health_check_job),
        IntervalTrigger(hours=settings.HEALTH_INTERVAL_HOURS),
        id="health_checks",
        name="Stream Health Verification",
        replace_existing=True
    )
    
    scheduler.start()
    logger.info("Scheduler: Background runner initialized.")

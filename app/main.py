import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.core.config import settings
from app.database.session import Base, engine, AsyncSessionLocal
from app.scheduler.jobs import setup_scheduler, scheduler
from app.services.playlist import PlaylistService
from app.api import manifest, catalog, meta, stream, health

async def run_initial_sync():
    """Triggers playlist synchronization in the background on startup."""
    logger.info("Startup: Initializing cache synchronization in background...")
    async with AsyncSessionLocal() as session:
        service = PlaylistService(session)
        try:
            await service.sync_playlists()
            logger.info("Startup: Background cache sync completed.")
        except Exception as e:
            logger.error(f"Startup: Initial background sync failed: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Create SQLite tables on startup
    logger.info("Lifespan: Ensuring database tables exist...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    # 2. Setup and start background scheduler
    setup_scheduler()
    
    # 3. Fire initial playlist sync task asynchronously (non-blocking)
    asyncio.create_task(run_initial_sync())
    
    yield
    
    # 4. Graceful shutdown
    logger.info("Lifespan: Shutting down background processes...")
    scheduler.shutdown()
    logger.info("Lifespan: Shutdown complete.")

app = FastAPI(
    title="IPTV Hub",
    description="Stremio/Nuvio Add-on server aggregating IPTV playlists",
    version="1.1.0",
    lifespan=lifespan
)

# CORS configuration is REQUIRED for Stremio players to access resource endpoints
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(manifest.router)
app.include_router(catalog.router)
app.include_router(meta.router)
app.include_router(stream.router)
app.include_router(health.router)

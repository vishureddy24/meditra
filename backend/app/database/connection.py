import asyncio
import dns.resolver
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import ConfigurationError
from app.config import get_settings

_client: AsyncIOMotorClient | None = None


def _enable_public_dns_fallback() -> None:
    """Switch dnspython's default resolver to public DNS when local hotspot DNS drops SRV queries."""
    resolver = dns.resolver.get_default_resolver()
    resolver.nameservers = ["8.8.8.8", "1.1.1.1"]
    print("[DB Warning] Local DNS timed out on MongoDB SRV lookup; using public DNS fallback (8.8.8.8, 1.1.1.1).")


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        raise RuntimeError("Database client is not initialised. Call connect_db() first.")
    return _client


def get_database() -> AsyncIOMotorDatabase:
    settings = get_settings()
    return get_client()[settings.mongodb_db_name]


async def connect_db() -> None:
    global _client
    settings = get_settings()
    _client = AsyncIOMotorClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=15_000,
        connectTimeoutMS=15_000,
        socketTimeoutMS=30_000,
    )
    # Ping to confirm connection with resilient retry and DNS fallback
    for attempt in range(3):
        try:
            await _client.admin.command("ping")
            print(f"[DB] Connected to MongoDB — database: {settings.mongodb_db_name}")
            return
        except ConfigurationError as exc:
            if "SRV" in str(exc) or "LifetimeTimeout" in str(exc) or "DNS" in str(exc):
                _enable_public_dns_fallback()
                _client.close()
                _client = AsyncIOMotorClient(
                    settings.mongodb_uri,
                    serverSelectionTimeoutMS=15_000,
                    connectTimeoutMS=15_000,
                    socketTimeoutMS=30_000,
                )
                continue
            if attempt == 2:
                raise
            await asyncio.sleep(1)
        except Exception:
            if attempt == 2:
                raise
            await asyncio.sleep(1)


async def close_db() -> None:
    global _client
    if _client:
        _client.close()
        _client = None
        print("[DB] MongoDB connection closed.")

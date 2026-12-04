from motor.motor_asyncio import AsyncIOMotorClient
from config import settings

class Database:
    client: AsyncIOMotorClient = None
    db = None

db_instance = Database()

async def connect_to_mongo():
    try:
        # Pydantic BaseSettings automatically reads MONGODB_URL from the .env file or local system environment.
        # Fallback to local default if empty.
        mongo_url = settings.MONGODB_URL or "mongodb://localhost:27017"
        db_instance.client = AsyncIOMotorClient(mongo_url)
        db_instance.db = db_instance.client[settings.DATABASE_NAME]
        print(f"Connected to MongoDB Cluster at: {mongo_url.split('@')[-1] if '@' in mongo_url else mongo_url}")
    except Exception as e:
        print(f"Failed to connect to MongoDB: {str(e)}")

async def close_mongo_connection():
    if db_instance.client:
        db_instance.client.close()
        print("Closed MongoDB connection.")

def get_database():
    return db_instance.db

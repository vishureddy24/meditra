import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from typing import Any, Dict

app = FastAPI(title="MediTra MongoDB Save Record Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MongoDB connection string (configure MONGODB_URL in doc_analysis_service/.env)
DEFAULT_MONGO_URI = "mongodb://localhost:27017"
MONGODB_URL = os.getenv("MONGODB_URL", DEFAULT_MONGO_URI)
DATABASE_NAME = os.getenv("DATABASE_NAME", "meditra_db")
COLLECTION_NAME = "patient_records"

client = None
db = None

@app.on_event("startup")
async def startup_db_client():
    global client, db
    try:
        client = AsyncIOMotorClient(MONGODB_URL)
        db = client[DATABASE_NAME]
        print(f"Successfully initialized MongoDB connection to cluster: {DATABASE_NAME}")
    except Exception as e:
        print(f"Failed to connect to MongoDB: {e}")

@app.on_event("shutdown")
async def shutdown_db_client():
    if client:
        client.close()
        print("MongoDB connection closed.")

@app.post("/save-record")
async def save_record(payload: Dict[str, Any]):
    if not payload:
        raise HTTPException(status_code=400, detail="Payload cannot be empty.")
    
    try:
        result = await db[COLLECTION_NAME].insert_one(payload)
        return {
            "status": "success",
            "inserted_id": str(result.inserted_id)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database insertion failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("save_record_service:app", host="0.0.0.0", port=8002, reload=True)

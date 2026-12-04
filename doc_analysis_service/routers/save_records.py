from fastapi import APIRouter, HTTPException, status
from database import get_database

router = APIRouter(tags=["Database Operations"])

@router.post("/save-record", summary="Save extracted medical report data directly to MongoDB")
async def save_record(payload: dict):
    db = get_database()
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database connection is not active."
        )
    
    try:
        # Save payload to 'patient_records' collection
        result = await db["patient_records"].insert_one(payload)
        return {
            "status": "success",
            "inserted_id": str(result.inserted_id)
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to insert record: {str(e)}"
        )

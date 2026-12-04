from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from services import extract_medical_entities

router = APIRouter(tags=["Medical Entity Extraction"])

class NERRequest(BaseModel):
    text: str = Field(..., description="The clinical / medical text to extract entities from")

@router.post("/biobert-extract", summary="Extract medical entities (Diagnosis, Prescription, Dosage) from text")
async def biobert_extract(payload: NERRequest):
    if not payload.text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text payload cannot be empty."
        )
        
    try:
        entities = await extract_medical_entities(payload.text)
        return {
            "status": "success",
            "entities_count": len(entities),
            "entities": entities
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"NER extraction failed: {str(e)}"
        )

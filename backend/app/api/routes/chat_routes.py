"""
FastAPI Routes for Workflow 7: AI Healthcare Chatbot.

Endpoints:
  POST   /api/v1/chat                      - Send message & receive patient-aware AI response
  POST   /api/chat                         - Alias
  GET    /api/v1/chat/history              - Retrieve conversation threads for current patient
  GET    /api/chat/history                 - Alias
  DELETE /api/v1/chat/history/{conv_id}    - Clear conversation thread
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, Field

from app.api.auth.middleware import get_current_user, CurrentUser
from app.services.chat_service import (
    process_patient_chat_message,
    get_patient_chat_history,
    delete_patient_conversation
)
from app.services.medication_safety.schemas import (
    EvidenceCardItem,
    CitationItem,
    SafetyMetadata
)

router = APIRouter(tags=["AI Healthcare Chatbot"])


class ChatMessageRequest(BaseModel):
    message: str = Field(..., description="User question or statement")
    conversation_id: Optional[str] = Field(None, description="Optional active conversation ID")


class SourceItem(BaseModel):
    type: str
    report_id: Optional[str] = None
    title: Optional[str] = None
    category: Optional[str] = None


class ChatMessageResponse(BaseModel):
    answer: str
    sources: List[SourceItem] = []
    conversation_id: str
    evidence_cards: List[EvidenceCardItem] = Field(default_factory=list)
    citations: List[CitationItem] = Field(default_factory=list)
    interaction_findings: List[Dict[str, Any]] = Field(default_factory=list)
    safety_metadata: Optional[SafetyMetadata] = None


@router.post(
    "/api/v1/chat",
    response_model=ChatMessageResponse,
    summary="Send a message to the AI Healthcare Chatbot",
)
@router.post(
    "/api/chat",
    response_model=ChatMessageResponse,
    summary="Send a message to the AI Healthcare Chatbot (alias)",
)
async def chat_endpoint(
    body: ChatMessageRequest,
    user: dict = Depends(get_current_user)
):
    """
    Processes patient questions using MongoDB records, Neo4j graph context,
    modular RAG medical knowledge, and Gemini LLM generation guarded by healthcare safety rules.
    """
    owner_user_id = user["uid"]
    patient_id = user.get("patient_id") or user["uid"]

    disallowed_owners = {
        "n8n_pipeline_agent",
        "mock_owner",
        "test_owner",
        "unknown",
        "none",
        "null",
        "system",
        "anonymous",
        "service_agent",
        "admin",
    }
    if owner_user_id.lower() in disallowed_owners:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Disallowed or placeholder user identity '{owner_user_id}' cannot execute chat queries."
        )

    try:
        res = await process_patient_chat_message(
            patient_id=patient_id,
            message=body.message,
            conversation_id=body.conversation_id,
            owner_user_id=owner_user_id
        )
        return ChatMessageResponse(**res)
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing your message: {str(exc)}"
        )


@router.get(
    "/api/v1/chat/history",
    summary="Get conversation history for current patient",
)
@router.get(
    "/api/chat/history",
    summary="Get conversation history for current patient (alias)",
)
async def chat_history_endpoint(
    user: dict = Depends(get_current_user)
):
    """
    Retrieves recent chat conversations belonging to the authenticated patient.
    """
    patient_id = user["uid"]
    history = await get_patient_chat_history(patient_id)
    return {"conversations": history}


@router.delete(
    "/api/v1/chat/history/{conversation_id}",
    summary="Delete a conversation thread",
)
async def delete_chat_thread_endpoint(
    conversation_id: str,
    user: dict = Depends(get_current_user)
):
    """
    Deletes a conversation thread belonging to the authenticated patient.
    """
    patient_id = user["uid"]
    success = await delete_patient_conversation(patient_id, conversation_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation thread not found or already deleted."
        )
    return {"success": True, "message": f"Conversation {conversation_id} deleted."}

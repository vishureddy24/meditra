import logging
from fastapi import APIRouter, HTTPException, status
from app.api.auth import CurrentUser
from app.schemas import DashboardResponse, FullDashboardResponse, KnowledgeGraphResponse
from app.services import get_dashboard_data, get_full_dashboard_data, get_patient_knowledge_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardResponse, summary="Get dashboard data")
async def get_dashboard(current_user: CurrentUser):
    uid = current_user["uid"]
    try:
        return await get_dashboard_data(uid)
    except Exception as exc:
        logger.error(f"Error fetching dashboard data for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve dashboard data",
        )


@router.get("/full", response_model=FullDashboardResponse, summary="Get full clinical health dashboard")
async def get_full_dashboard(current_user: CurrentUser):
    uid = current_user["uid"]
    try:
        return await get_full_dashboard_data(uid)
    except Exception as exc:
        logger.error(f"Error fetching full dashboard data for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve full clinical dashboard data",
        )


@router.get("/knowledge-graph", response_model=KnowledgeGraphResponse, summary="Get patient 2-hop clinical knowledge graph")
async def get_knowledge_graph(current_user: CurrentUser):
    uid = current_user["uid"]
    try:
        return await get_patient_knowledge_graph(uid)
    except Exception as exc:
        logger.error(f"Error retrieving knowledge graph for user '{uid}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve clinical knowledge graph",
        )


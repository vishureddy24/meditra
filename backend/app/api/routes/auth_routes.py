"""
/auth endpoints — called by the frontend after Firebase authentication
to materialise the user record and profile in MongoDB.
"""

from fastapi import APIRouter
from app.api.auth import CurrentUser
from app.schemas import UserResponse, MessageResponse
from app.services import get_or_create_user, get_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse, summary="Post-login sync")
async def post_login(current_user: CurrentUser):
    """
    Called immediately after a successful Firebase sign-in.
    Returns the synchronized MongoDB user record.
    """
    return UserResponse(**current_user)


@router.get("/me", response_model=UserResponse, summary="Get current user")
async def get_me(current_user: CurrentUser):
    """Returns the authenticated user record from MongoDB."""
    return UserResponse(**current_user)

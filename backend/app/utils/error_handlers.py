"""
Global exception handlers for the FastAPI application.

Covers:
  - Request validation errors (422)
  - ValueError (400)
  - HTTPException pass-through (FastAPI handles natively — no handler needed)
  - MongoDB / network timeouts (503)
  - Firebase unavailable (503)
  - Generic unexpected errors (500)
"""

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

import pymongo.errors
import firebase_admin.exceptions


def register_error_handlers(app: FastAPI) -> None:

    # ── 422 Validation ────────────────────────────────────────────────────────
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        errors = []
        for error in exc.errors():
            field = " → ".join(str(loc) for loc in error["loc"] if loc != "body")
            errors.append({"field": field or "body", "message": error["msg"]})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "Validation error", "errors": errors},
        )

    # ── 400 Bad value ─────────────────────────────────────────────────────────
    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    # ── 503 MongoDB unavailable ───────────────────────────────────────────────
    @app.exception_handler(pymongo.errors.ServerSelectionTimeoutError)
    async def mongo_timeout_handler(request: Request, exc: pymongo.errors.ServerSelectionTimeoutError):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database is temporarily unavailable. Please try again shortly."},
        )

    @app.exception_handler(pymongo.errors.NetworkTimeout)
    async def mongo_network_handler(request: Request, exc: pymongo.errors.NetworkTimeout):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database network timeout. Please try again."},
        )

    # ── 503 Firebase unavailable ──────────────────────────────────────────────
    @app.exception_handler(firebase_admin.exceptions.UnavailableError)
    async def firebase_unavailable_handler(request: Request, exc: firebase_admin.exceptions.UnavailableError):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Authentication service temporarily unavailable."},
        )

    # ── 500 Catch-all (must NOT swallow HTTPException) ────────────────────────
    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        # Determine origin for CORS
        origin = request.headers.get("origin", "http://localhost:5173")
        cors_headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        }
        
        if isinstance(exc, HTTPException):
            headers = dict(cors_headers)
            if exc.headers:
                headers.update(exc.headers)
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": exc.detail},
                headers=headers,
            )
            
        import traceback
        print("GENERIC EXCEPTION ENCOUNTERED:")
        traceback.print_exc()
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": f"An unexpected error occurred: {str(exc)}"},
            headers=cors_headers,
        )

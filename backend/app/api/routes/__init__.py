from fastapi import APIRouter
from .auth_routes import router as auth_router
from .profile_routes import router as profile_router
from .report_routes import router as report_router
from .dashboard_routes import router as dashboard_router
from .process_report import router as process_router
from .pipeline_routes import router as pipeline_router
from .admin_routes import router as admin_router
from .access_routes import router as access_router
from .doctor_routes import router as doctor_router
from .hospital_routes import router as hospital_router
from .appointment_routes import router as appointment_router
from .consent_routes import router as consent_router
from .ml_routes import router as ml_router
from .chat_routes import router as chat_router
from .standardization_routes import router as standardization_router
from .medication_safety_routes import router as medication_safety_router
from .pharmacy_routes import router as pharmacy_router
from .patient_share_routes import patient_share_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(profile_router)
api_router.include_router(report_router)
api_router.include_router(dashboard_router)
api_router.include_router(process_router)
api_router.include_router(pipeline_router)
api_router.include_router(admin_router)
api_router.include_router(access_router)
api_router.include_router(doctor_router)
api_router.include_router(hospital_router)
api_router.include_router(appointment_router)
api_router.include_router(consent_router)
api_router.include_router(medication_safety_router)
api_router.include_router(pharmacy_router)
api_router.include_router(patient_share_router)

__all__ = ["api_router", "ml_router", "chat_router", "standardization_router", "medication_safety_router", "pharmacy_router", "patient_share_router"]

import hashlib
from datetime import datetime, timezone
from typing import Optional
from app.database import audit_logs_collection


async def get_last_audit_chain() -> tuple[int, str]:
    """
    Retrieves the highest sequence number and event hash to chain the next log.
    """
    last_log = await audit_logs_collection().find_one(
        sort=[("sequence_number", -1)]
    )
    if not last_log:
        return 0, "0" * 64
    return last_log.get("sequence_number", 0), last_log.get("event_hash", "0" * 64)


async def log_audit_event(
    event_type: str,
    actor_user_id: str,
    actor_role: str,
    outcome: str,  # success | failure
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    patient_id: Optional[str] = None,
    doctor_id: Optional[str] = None,
    appointment_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    metadata: Optional[dict] = None
) -> dict:
    """
    Writes an append-only, tamper-evident audit event log with SHA-256 chaining.
    """
    last_seq, last_hash = await get_last_audit_chain()
    next_seq = last_seq + 1

    now = datetime.now(timezone.utc)
    timestamp_str = now.isoformat()

    # Construct chaining payload (no patient medical data included)
    hash_payload = (
        f"{last_hash}"
        f":{next_seq}"
        f":{event_type}"
        f":{actor_user_id}"
        f":{target_id or ''}"
        f":{outcome}"
        f":{timestamp_str}"
    )

    event_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()

    audit_doc = {
        "sequence_number": next_seq,
        "event_type": event_type,
        "actor_user_id": actor_user_id,
        "actor_role": actor_role,
        "outcome": outcome,
        "target_type": target_type,
        "target_id": target_id,
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "appointment_id": appointment_id,
        "timestamp": now,
        "ip_address": ip_address,
        "user_agent": user_agent,
        "previous_event_hash": last_hash,
        "event_hash": event_hash,
        "metadata": metadata or {}
    }

    await audit_logs_collection().insert_one(audit_doc)
    return audit_doc

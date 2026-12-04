"""
Neo4j Graph Database Driver Connection & Helper.

Provides graph query capabilities for patient health relationships:
- Patient -> HAS_DISEASE -> Disease
- Patient -> TAKES -> Medicine
- Patient -> HAS_LAB_RESULT -> LabResult
- Patient -> HAS_ALLERGY -> Allergy

Handles offline / unconfigured Neo4j instances gracefully with fallback.
"""

import logging
import re
from typing import Any, Dict, List, Optional
from app.config import get_settings

logger = logging.getLogger(__name__)

_neo4j_driver = None


def get_neo4j_driver():
    global _neo4j_driver
    if _neo4j_driver is not None:
        return _neo4j_driver

    settings = get_settings()
    if not settings.neo4j_uri:
        return None

    if not settings.neo4j_password:
        logger.error('[Neo4j Error] Missing NEO4J_PASSWORD in backend/.env. Cannot connect to Neo4j.')
        raise ValueError('NEO4J_PASSWORD is required in backend/.env to connect to Neo4j.')

    try:
        from neo4j import GraphDatabase
        _neo4j_driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password)
        )
        logger.info(f"[Neo4j] Driver initialised for {settings.neo4j_uri}")
        return _neo4j_driver
    except Exception as exc:
        logger.warning(f"[Neo4j Warning] Connection unavailable ({exc}). Graph retrieval will fallback gracefully.")
        return None


def close_neo4j():
    global _neo4j_driver
    if _neo4j_driver:
        try:
            _neo4j_driver.close()
        except Exception:
            pass
        _neo4j_driver = None
        logger.info("[Neo4j] Driver connection closed.")


async def get_patient_graph_context(
    patient_id: str,
    owner_user_id: Optional[str] = None,
    exclude_test_reports: bool = True,
) -> Dict[str, Any]:
    """
    Queries Neo4j graph relationships for a specific patient.
    Returns structured dict with diseases, medicines, labs, symptoms, allergies.
    Returns empty structures gracefully if Neo4j is offline or unpopulated.
    """
    driver = get_neo4j_driver()
    if not driver:
        return {
            "diseases": [],
            "medicines": [],
            "labs": [],
            "symptoms": [],
            "allergies": [],
            "source": "neo4j_unavailable"
        }

    settings = get_settings()
    try:
        with driver.session(database=settings.neo4j_database) as session:
            cypher_query = """
            MATCH (p:Patient {id: $patient_id})
            WHERE ($owner_user_id IS NULL OR p.owner_user_id = $owner_user_id)
            OPTIONAL MATCH (p)-[:HAS_REPORT]->(r:MedicalReport)-[rel:DOCUMENTS]->(d:Disease)
            WHERE rel.assertion = 'PRESENT'
              AND (rel.review_required IS NULL OR rel.review_required = false)
              AND ($exclude_test = false OR NOT (
                  toLower(coalesce(r.id, '')) STARTS WITH 'test-'
                  OR toLower(coalesce(r.id, '')) STARTS WITH '#test-'
                  OR coalesce(r.is_test, false) = true
              ))
            OPTIONAL MATCH (p)-[:HAS_REPORT]->(rm:MedicalReport)-[:PRESCRIBES]->(m:Medicine)
            WHERE ($exclude_test = false OR NOT (
                  toLower(coalesce(rm.id, '')) STARTS WITH 'test-'
                  OR toLower(coalesce(rm.id, '')) STARTS WITH '#test-'
                  OR coalesce(rm.is_test, false) = true
              ))
            OPTIONAL MATCH (p)-[:HAS_REPORT]->(rl:MedicalReport)-[:CONTAINS_RESULT]->(l:LabResult)
            WHERE ($exclude_test = false OR NOT (
                  toLower(coalesce(rl.id, '')) STARTS WITH 'test-'
                  OR toLower(coalesce(rl.id, '')) STARTS WITH '#test-'
                  OR coalesce(rl.is_test, false) = true
              ))
            OPTIONAL MATCH (p)-[:EXPERIENCES_SYMPTOM]->(s:Symptom)
            OPTIONAL MATCH (p)-[:HAS_ALLERGY]->(a:Allergy)
            RETURN 
                collect(DISTINCT d.name) as diseases,
                collect(DISTINCT m.name) as medicines,
                collect(DISTINCT l.name) as labs,
                collect(DISTINCT s.name) as symptoms,
                collect(DISTINCT a.name) as allergies
            """
            result = session.run(
                cypher_query,
                patient_id=patient_id,
                owner_user_id=owner_user_id,
                exclude_test=exclude_test_reports,
            )
            record = result.single()
            if record:
                return {
                    "diseases": [x for x in record["diseases"] if x],
                    "medicines": [x for x in record["medicines"] if x],
                    "labs": [x for x in record["labs"] if x],
                    "symptoms": [x for x in record.get("symptoms", []) if x],
                    "allergies": [x for x in record["allergies"] if x],
                    "source": "neo4j"
                }
    except Exception as exc:
        logger.warning(f"[Neo4j Query Error] Graph retrieval failed for patient {patient_id}: {exc}")

    return {
        "diseases": [],
        "medicines": [],
        "labs": [],
        "symptoms": [],
        "allergies": [],
        "source": "neo4j_fallback"
    }


async def save_patient_graph_nodes(
    patient_id: str,
    patient_name: Optional[str],
    report_id: str,
    entities: List[Dict[str, Any]],
    owner_user_id: Optional[str] = None,
    internal_report_id: Optional[str] = None,
    internal_entity_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates/merges graph relationships for a patient and extracted entities.
    Preserves:
      - Multi-mention provenance: Each mention has a unique mention_id on [:DOCUMENTS]
      - Clinical assertion fidelity: PRESENT vs POSSIBLE vs NEGATED vs HISTORICAL
      - Scoped ownership: Patient and MedicalReport nodes scoped by owner_user_id
      - Symptoms: Retained via [:REPORTS_SYMPTOM] and [:EXPERIENCES_SYMPTOM]
      - Review gates: Generic mappings marked REVIEW_REQUIRED and excluded from active diagnoses
      - Strict Idempotency: All nodes and relationships use MERGE semantics
    """
    driver = get_neo4j_driver()
    if not driver:
        logger.info(f"[Neo4j] Driver not available. Neo4j is offline/unconfigured. Buffering {len(entities)} entities for MongoDB persistence.")
        return {
            "success": True,
            "status": "completed",
            "patient_id": patient_id,
            "report_id": report_id,
            "node_count": 0,
            "relationship_count": 0,
            "graph_persisted": False,
            "source": "neo4j_unavailable",
            "warning": "Neo4j service is offline at configured URI. Graph relationships buffered in MongoDB persistence."
        }

    settings = get_settings()
    # Ensure owner_id is never assigned system service agent identity
    owner_id = patient_id if owner_user_id in (None, "", "n8n_pipeline_agent") else owner_user_id
    try:
        node_count = 0
        rel_count = 0

        with driver.session(database=settings.neo4j_database) as session:
            # 1. Idempotently merge Patient node scoped to owner
            session.run(
                """
                MERGE (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                ON CREATE SET 
                    p.patient_external_id = $patient_id,
                    p.owner_user_id = $owner_id,
                    p.name = $patient_name,
                    p.created_at = datetime()
                ON MATCH SET 
                    p.name = coalesce($patient_name, p.name),
                    p.updated_at = datetime()
                """,
                patient_id=patient_id,
                owner_id=owner_id,
                patient_name=patient_name or "Unknown Patient",
            )
            node_count += 1

            # 2. Idempotently merge MedicalReport node scoped to owner
            session.run(
                """
                MERGE (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                ON CREATE SET 
                    r.report_external_id = $report_id,
                    r.patient_external_id = $patient_id,
                    r.owner_user_id = $owner_id,
                    r.internal_report_id = $internal_report_id,
                    r.internal_entity_id = $internal_entity_id,
                    r.document_type = "PDF Medical Report",
                    r.created_at = datetime()
                ON MATCH SET 
                    r.internal_report_id = coalesce($internal_report_id, r.internal_report_id),
                    r.internal_entity_id = coalesce($internal_entity_id, r.internal_entity_id),
                    r.updated_at = datetime()
                """,
                report_id=report_id,
                owner_id=owner_id,
                patient_id=patient_id,
                internal_report_id=internal_report_id,
                internal_entity_id=internal_entity_id,
            )
            node_count += 1

            # 3. Link (Patient)-[:HAS_REPORT]->(MedicalReport)
            session.run(
                """
                MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                MERGE (p)-[:HAS_REPORT]->(r)
                """,
                patient_id=patient_id,
                owner_id=owner_id,
                report_id=report_id,
            )
            rel_count += 1

            # 4. Link clinical entities with multi-mention provenance
            for idx, ent in enumerate(entities):
                start = ent.get("start")
                end = ent.get("end")
                ent_type = str(ent.get("entity_type", "")).upper()
                std = ent.get("standardization") if isinstance(ent.get("standardization"), dict) else {}
                name = str(ent.get("display") or std.get("display") or ent.get("source_text") or "").strip()
                code = str(ent.get("code") or std.get("code") or "")
                system = str(ent.get("system") or std.get("system") or "")
                confidence = float(ent.get("source_confidence") or 1.0)
                assertion = str(ent.get("assertion", "PRESENT")).upper()
                source_text = str(ent.get("source_text") or name).strip()

                if not name and not source_text:
                    continue

                if ent.get("mention_id"):
                    mention_id = str(ent["mention_id"])
                elif start is not None and end is not None:
                    slug = re.sub(r'[^a-zA-Z0-9]+', '_', source_text.strip().lower())[:12]
                    mention_id = f"{report_id}:{ent_type}:{start}_{end}:{slug}"
                else:
                    slug = re.sub(r'[^a-zA-Z0-9]+', '_', source_text.strip().lower())[:12]
                    mention_id = f"{report_id}:{ent_type}:{slug}_{idx+1}"

                # Review gate: Unverified generic mappings
                is_review_required = bool(
                    (source_text.lower() == "hypertension" and code == "BA00.Z")
                    or (source_text.lower() in ("myocardial infarction", "acute myocardial infarction", "heart attack") and code == "BA41.Z")
                )
                status_flag = "REVIEW_REQUIRED" if is_review_required else "VERIFIED"

                if ent_type == "DISEASE":
                    # Merge Disease concept node keyed by system + code if available, else name
                    if system and code:
                        session.run(
                            """
                            MERGE (d:Disease {system: $system, code: $code})
                            ON CREATE SET d.name = $name, d.display = $name
                            ON MATCH SET d.name = coalesce(d.name, $name)
                            """,
                            system=system,
                            code=code,
                            name=name,
                        )
                        node_count += 1

                        # Unique mention-level provenance link
                        session.run(
                            """
                            MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                            MATCH (d:Disease {system: $system, code: $code})
                            MERGE (r)-[rel:DOCUMENTS {mention_id: $mention_id}]->(d)
                            ON CREATE SET 
                                rel.source_text = $source_text,
                                rel.assertion = $assertion,
                                rel.confidence = $confidence,
                                rel.review_required = $is_review_required,
                                rel.status = $status_flag,
                                rel.created_at = datetime()
                            ON MATCH SET 
                                rel.source_text = $source_text,
                                rel.assertion = $assertion,
                                rel.confidence = $confidence,
                                rel.review_required = $is_review_required,
                                rel.status = $status_flag,
                                rel.updated_at = datetime()
                            """,
                            report_id=report_id,
                            owner_id=owner_id,
                            system=system,
                            code=code,
                            mention_id=mention_id,
                            source_text=source_text,
                            assertion=assertion,
                            confidence=confidence,
                            is_review_required=is_review_required,
                            status_flag=status_flag,
                        )
                        rel_count += 1

                        # Active condition: ONLY if assertion is PRESENT and NOT review_required
                        if assertion == "PRESENT" and not is_review_required:
                            session.run(
                                """
                                MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id}), (d:Disease {system: $system, code: $code})
                                MERGE (p)-[rel_act:HAS_ACTIVE_DISEASE]->(d)
                                ON CREATE SET rel_act.last_reported = datetime(), rel_act.provenance_report = $report_id
                                ON MATCH SET rel_act.last_reported = datetime()
                                """,
                                patient_id=patient_id,
                                owner_id=owner_id,
                                system=system,
                                code=code,
                                report_id=report_id,
                            )
                            rel_count += 1
                    else:
                        # Unmapped disease: Dual-label :Disease:UnmappedDisease keyed deterministically by mention_id
                        session.run(
                            """
                            MERGE (d:Disease:UnmappedDisease {id: $mention_id})
                            ON CREATE SET 
                                d.name = $name,
                                d.display = $name,
                                d.source_text = $source_text,
                                d.unmapped = true,
                                d.created_at = datetime()
                            ON MATCH SET 
                                d.name = coalesce(d.name, $name)
                            """,
                            mention_id=mention_id,
                            name=name,
                            source_text=source_text,
                        )
                        node_count += 1

                        session.run(
                            """
                            MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                            MATCH (d:Disease:UnmappedDisease {id: $mention_id})
                            MERGE (r)-[rel:DOCUMENTS {mention_id: $mention_id}]->(d)
                            ON CREATE SET 
                                rel.source_text = $source_text,
                                rel.assertion = $assertion,
                                rel.confidence = $confidence,
                                rel.review_required = true,
                                rel.status = "UNMAPPED_REVIEW_REQUIRED",
                                rel.created_at = datetime()
                            ON MATCH SET 
                                rel.source_text = $source_text,
                                rel.assertion = $assertion,
                                rel.confidence = $confidence,
                                rel.review_required = true,
                                rel.status = "UNMAPPED_REVIEW_REQUIRED",
                                rel.updated_at = datetime()
                            """,
                            report_id=report_id,
                            owner_id=owner_id,
                            mention_id=mention_id,
                            source_text=source_text,
                            assertion=assertion,
                            confidence=confidence,
                        )
                        rel_count += 1

                elif ent_type == "SYMPTOM":
                    symptom_name = re.sub(r'\s+', ' ', source_text.strip().lower())
                    session.run(
                        """
                        MERGE (s:Symptom {name: $symptom_name})
                        ON CREATE SET 
                            s.display = $source_text,
                            s.created_at = datetime()
                        """,
                        symptom_name=symptom_name,
                        source_text=source_text.strip(),
                    )
                    node_count += 1

                    session.run(
                        """
                        MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                        MATCH (s:Symptom {name: $symptom_name})
                        MERGE (r)-[rel:REPORTS_SYMPTOM {mention_id: $mention_id}]->(s)
                        ON CREATE SET 
                            rel.source_text = $source_text,
                            rel.assertion = $assertion,
                            rel.confidence = $confidence,
                            rel.created_at = datetime()
                        ON MATCH SET 
                            rel.source_text = $source_text,
                            rel.assertion = $assertion,
                            rel.confidence = $confidence,
                            rel.updated_at = datetime()
                        """,
                        report_id=report_id,
                        owner_id=owner_id,
                        symptom_name=symptom_name,
                        mention_id=mention_id,
                        source_text=source_text,
                        assertion=assertion,
                        confidence=confidence,
                    )
                    rel_count += 1

                    if assertion == "PRESENT":
                        session.run(
                            """
                            MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id}), (s:Symptom {name: $symptom_name})
                            MERGE (p)-[rel_act:EXPERIENCES_SYMPTOM]->(s)
                            ON CREATE SET rel_act.last_reported = datetime(), rel_act.provenance_report = $report_id
                            ON MATCH SET rel_act.last_reported = datetime()
                            """,
                            patient_id=patient_id,
                            owner_id=owner_id,
                            symptom_name=symptom_name,
                            report_id=report_id,
                        )
                        rel_count += 1

                elif ent_type == "MEDICINE":
                    clean_sys = system.strip()
                    clean_c = code.strip()
                    is_med_review = bool(
                        source_text.lower() in ("medication", "medicine", "drug", "prescription", "pills", "tablet", "injections", "drugs")
                        or not (clean_sys and clean_c)
                    )
                    med_status = "REVIEW_REQUIRED" if is_med_review else "VERIFIED"

                    if clean_sys and clean_c:
                        # Concept-level Medicine node keyed strictly by (system, code)
                        session.run(
                            """
                            MERGE (m:Medicine {system: $system, code: $code})
                            ON CREATE SET 
                                m.name = $name,
                                m.display = $name,
                                m.created_at = datetime()
                            ON MATCH SET 
                                m.name = coalesce(m.name, $name)
                            """,
                            system=clean_sys,
                            code=clean_c,
                            name=name,
                        )
                        node_count += 1

                        session.run(
                            """
                            MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                            MATCH (m:Medicine {system: $system, code: $code})
                            MERGE (r)-[rel:PRESCRIBES {mention_id: $mention_id}]->(m)
                            ON CREATE SET 
                                rel.source_text = $source_text,
                                rel.confidence = $confidence,
                                rel.assertion = $assertion,
                                rel.review_required = $is_med_review,
                                rel.status = $med_status,
                                rel.created_at = datetime()
                            ON MATCH SET 
                                rel.source_text = $source_text,
                                rel.confidence = $confidence,
                                rel.assertion = $assertion,
                                rel.review_required = $is_med_review,
                                rel.status = $med_status,
                                rel.updated_at = datetime()
                            """,
                            report_id=report_id,
                            owner_id=owner_id,
                            system=clean_sys,
                            code=clean_c,
                            mention_id=mention_id,
                            source_text=source_text,
                            confidence=confidence,
                            assertion=assertion,
                            is_med_review=is_med_review,
                            med_status=med_status,
                        )
                        rel_count += 1

                        # Active condition: ONLY if assertion is PRESENT and NOT review_required
                        if assertion == "PRESENT" and not is_med_review:
                            session.run(
                                """
                                MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id}), (m:Medicine {system: $system, code: $code})
                                MERGE (p)-[rel_act:TAKES]->(m)
                                ON CREATE SET rel_act.last_reported = datetime(), rel_act.provenance_report = $report_id
                                ON MATCH SET rel_act.last_reported = datetime()
                                """,
                                patient_id=patient_id,
                                owner_id=owner_id,
                                system=clean_sys,
                                code=clean_c,
                                report_id=report_id,
                            )
                            rel_count += 1
                    else:
                        # Unmapped medicine: Dual-label :Medicine:UnmappedMedicine keyed deterministically by mention_id
                        session.run(
                            """
                            MERGE (m:Medicine:UnmappedMedicine {id: $mention_id})
                            ON CREATE SET 
                                m.name = $name,
                                m.display = $name,
                                m.source_text = $source_text,
                                m.unmapped = true,
                                m.created_at = datetime()
                            ON MATCH SET 
                                m.name = coalesce(m.name, $name)
                            """,
                            mention_id=mention_id,
                            name=name,
                            source_text=source_text,
                        )
                        node_count += 1

                        session.run(
                            """
                            MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                            MATCH (m:Medicine:UnmappedMedicine {id: $mention_id})
                            MERGE (r)-[rel:PRESCRIBES {mention_id: $mention_id}]->(m)
                            ON CREATE SET 
                                rel.source_text = $source_text,
                                rel.confidence = $confidence,
                                rel.assertion = $assertion,
                                rel.review_required = true,
                                rel.status = "UNMAPPED_REVIEW_REQUIRED",
                                rel.created_at = datetime()
                            ON MATCH SET 
                                rel.source_text = $source_text,
                                rel.confidence = $confidence,
                                rel.assertion = $assertion,
                                rel.review_required = true,
                                rel.status = "UNMAPPED_REVIEW_REQUIRED",
                                rel.updated_at = datetime()
                            """,
                            report_id=report_id,
                            owner_id=owner_id,
                            mention_id=mention_id,
                            source_text=source_text,
                            confidence=confidence,
                            assertion=assertion,
                        )
                        rel_count += 1

                elif ent_type in ("LAB_TEST", "LAB_RESULT"):
                    session.run(
                        """
                        MERGE (l:LabResult {name: $name})
                        ON CREATE SET l.code = $code, l.system = $system
                        """,
                        name=name,
                        code=code,
                        system=system,
                    )
                    node_count += 1

                    session.run(
                        """
                        MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                        MATCH (l:LabResult {name: $name})
                        MERGE (r)-[rel:CONTAINS_RESULT {mention_id: $mention_id}]->(l)
                        ON CREATE SET 
                            rel.source_text = $source_text,
                            rel.confidence = $confidence,
                            rel.created_at = datetime()
                        ON MATCH SET 
                            rel.source_text = $source_text,
                            rel.confidence = $confidence,
                            rel.updated_at = datetime()
                        """,
                        report_id=report_id,
                        owner_id=owner_id,
                        name=name,
                        mention_id=mention_id,
                        source_text=source_text,
                        confidence=confidence,
                    )
                    rel_count += 1

        logger.info(f"[Neo4j] Successfully persisted graph for patient {patient_id}, report {report_id} (nodes: {node_count}, rels: {rel_count})")
        return {
            "success": True,
            "status": "completed",
            "patient_id": patient_id,
            "report_id": report_id,
            "node_count": node_count,
            "relationship_count": rel_count,
            "graph_persisted": True,
            "source": "neo4j"
        }
    except Exception as exc:
        logger.warning(f"[Neo4j Error] Graph save failed for patient {patient_id}: {exc}")
        return {
            "success": True,
            "status": "completed",
            "patient_id": patient_id,
            "report_id": report_id,
            "node_count": 0,
            "relationship_count": 0,
            "graph_persisted": False,
            "source": "neo4j_unavailable",
            "warning": f"Neo4j save failed ({exc}). Graph buffered in MongoDB."
        }


async def sync_medication_exposures_to_graph(
    owner_user_id: str,
    patient_id: str,
    exposures: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Idempotently synchronizes reconciled patient medication exposures into Neo4j:
      (Patient)-[:HAS_MEDICATION {is_current}]->(MedicationExposure)
      (MedicalReport)-[:DOCUMENTS_MEDICATION]->(MedicationExposure)
      (MedicationExposure)-[:REFERENCES_MEDICINE]->(Medicine)

    Preserves historical exposures without overwriting and maintains tenant isolation.
    """
    driver = get_neo4j_driver()
    if not driver:
        return {"synced": False, "reason": "driver_unavailable"}

    # Strict Fail-Closed Guard Against Synthetic/Unverified Exposures
    clean_pid = str(patient_id or "").strip().lower()
    clean_oid = str(owner_user_id or "").strip().lower()

    if (
        clean_oid in ("", "none", "n8n_pipeline_agent", "system", "anonymous", "mock_owner", "test_owner") or
        clean_pid in ("", "none") or
        any(clean_pid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
        any(clean_oid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth"))
    ):
        logger.info(f"[Neo4j Exposure Guard] Blocked synthetic medication exposure sync for patient '{patient_id}'")
        return {
            "synced": False,
            "blocked": True,
            "reason": "SYNTHETIC_EXPOSURE_BLOCKED",
            "message": "Direct Neo4j medication exposure sync blocked for synthetic or disallowed owner identity."
        }

    settings = get_settings()
    owner_id = owner_user_id
    synced_count = 0

    try:
        with driver.session(database=settings.neo4j_database) as session:
            # 1. Ensure Patient exists
            session.run(
                """
                MERGE (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                ON CREATE SET p.created_at = datetime()
                """,
                patient_id=patient_id,
                owner_id=owner_id
            )

            # 2. Iterate exposures
            for exp in exposures:
                exp_id = str(exp["exposure_id"])
                raw_name = str(exp.get("raw_name") or "")
                std_name = str(exp.get("standardized_name") or raw_name)
                rx_code = str(exp.get("rxnorm_code") or "").strip()
                status = str(exp.get("status") or "UNCERTAIN").upper()
                is_current = bool(status in ("CURRENTLY_PRESCRIBED", "PATIENT_REPORTED"))
                dose = str(exp.get("dose_and_frequency") or "")
                route = str(exp.get("route") or "")
                report_id = str(exp.get("report_id") or "")

                # A. Concept Medicine node (Shared)
                if rx_code:
                    session.run(
                        """
                        MERGE (m:Medicine {system: 'RxNorm', code: $code})
                        ON CREATE SET m.name = $name, m.display = $name, m.created_at = datetime()
                        ON MATCH SET m.name = coalesce(m.name, $name)
                        """,
                        code=rx_code,
                        name=std_name
                    )
                else:
                    session.run(
                        """
                        MERGE (m:Medicine:UnmappedMedicine {id: $id})
                        ON CREATE SET m.name = $name, m.display = $name, m.unmapped = true, m.created_at = datetime()
                        ON MATCH SET m.name = coalesce(m.name, $name)
                        """,
                        id=f"unmapped_med_{_slugify_name(std_name)}",
                        name=std_name
                    )

                # B. Patient-specific MedicationExposure node (Tenant-scoped)
                session.run(
                    """
                    MERGE (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                    ON CREATE SET 
                        me.patient_id = $patient_id,
                        me.raw_name = $raw_name,
                        me.standardized_name = $std_name,
                        me.rxnorm_code = $rx_code,
                        me.status = $status,
                        me.dose = $dose,
                        me.route = $route,
                        me.is_current = $is_current,
                        me.created_at = datetime()
                    ON MATCH SET 
                        me.status = $status,
                        me.is_current = $is_current,
                        me.dose = coalesce($dose, me.dose),
                        me.updated_at = datetime()
                    """,
                    exposure_id=exp_id,
                    owner_id=owner_id,
                    patient_id=patient_id,
                    raw_name=raw_name,
                    std_name=std_name,
                    rx_code=rx_code,
                    status=status,
                    dose=dose,
                    route=route,
                    is_current=is_current
                )

                # C. Link (Patient)-[:HAS_MEDICATION]->(MedicationExposure)
                # Note: status and is_current live strictly on MedicationExposure node, not duplicated on relationship
                session.run(
                    """
                    MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                    MATCH (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                    MERGE (p)-[r:HAS_MEDICATION]->(me)
                    ON CREATE SET r.created_at = datetime()
                    ON MATCH SET r.updated_at = datetime()
                    """,
                    patient_id=patient_id,
                    owner_id=owner_id,
                    exposure_id=exp_id
                )

                # D. Link (MedicationExposure)-[:REFERENCES_MEDICINE]->(Medicine)
                if rx_code:
                    session.run(
                        """
                        MATCH (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                        MATCH (m:Medicine {system: 'RxNorm', code: $code})
                        MERGE (me)-[:REFERENCES_MEDICINE]->(m)
                        """,
                        exposure_id=exp_id,
                        owner_id=owner_id,
                        code=rx_code
                    )
                else:
                    session.run(
                        """
                        MATCH (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                        MATCH (m:Medicine:UnmappedMedicine {id: $id})
                        MERGE (me)-[:REFERENCES_MEDICINE]->(m)
                        """,
                        exposure_id=exp_id,
                        owner_id=owner_id,
                        id=f"unmapped_med_{_slugify_name(std_name)}"
                    )

                # E. Link to MedicalReport if from report
                if report_id and report_id != "patient_profile":
                    session.run(
                        """
                        MATCH (r:MedicalReport {id: $report_id, owner_user_id: $owner_id})
                        MATCH (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                        MERGE (r)-[:DOCUMENTS_MEDICATION]->(me)
                        """,
                        report_id=report_id,
                        owner_id=owner_id,
                        exposure_id=exp_id
                    )

                synced_count += 1

        logger.info(f"[Neo4j] Synced {synced_count} medication exposures for patient {patient_id}")
        return {"synced": True, "count": synced_count}
    except Exception as exc:
        logger.error(f"[Neo4j Exposure Sync Error] {exc}")
        return {"synced": False, "error": str(exc)}


def _slugify_name(text: str) -> str:
    return re.sub(r'[^a-zA-Z0-9]+', '_', text.strip().lower()).strip('_')[:24]


async def ensure_phase5_graph_constraints():
    """Ensures unique constraints and indexes for Phase 5 interaction graph."""
    driver = get_neo4j_driver()
    if not driver:
        return
    settings = get_settings()
    try:
        with driver.session(database=settings.neo4j_database) as session:
            # 1. Tenant-scoped uniqueness constraints
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (mr:MedicalReport) REQUIRE (mr.owner_user_id, mr.id) IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Patient) REQUIRE (p.owner_user_id, p.id) IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (me:MedicationExposure) REQUIRE me.exposure_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (pia:PatientInteractionAnalysis) REQUIRE pia.analysis_id IS UNIQUE")

            # 2. Constraints on unique concept identifiers (Shared Concept Layer)
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (i:Interaction) REQUIRE i.interaction_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (ie:InteractionEvidence) REQUIRE ie.evidence_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (es:EvidenceSource) REQUIRE es.source_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (f:Food) REQUIRE f.name IS UNIQUE")

            # 3. Tenant query indexes
            session.run("CREATE INDEX IF NOT EXISTS FOR (pia:PatientInteractionAnalysis) ON (pia.owner_user_id, pia.patient_id)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (me:MedicationExposure) ON (me.owner_user_id, me.patient_id)")
    except Exception as exc:
        logger.warning(f"[Neo4j Constraints Warning] {exc}")


async def sync_patient_interaction_analysis_to_graph(
    owner_user_id: str,
    patient_id: str,
    analysis_data: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Persists and links a PatientInteractionAnalysis node into the Neo4j graph:
      (p:Patient)-[:HAS_ANALYSIS]->(pia:PatientInteractionAnalysis)
      (pia)-[:EVALUATED_EXPOSURE]->(me:MedicationExposure)
      (pia)-[:IDENTIFIED_INTERACTION]->(i:Interaction)
      (i)-[:SUPPORTED_BY]->(ie:InteractionEvidence)-[:DERIVED_FROM]->(:EvidenceSource)

    Separates tenant-scoped patient analysis from shared concept knowledge.
    Fails closed: Any synthetic, mock, test, or unverified execution context is rejected.
    """
    driver = get_neo4j_driver()
    if not driver:
        return {"synced": False, "reason": "driver_unavailable"}

    # Strict Fail-Closed Guard Against Synthetic Fixtures & Disallowed Contexts
    eval_ctx = str(analysis_data.get("evaluation_context") or "").strip().upper()
    clean_pid = str(patient_id or "").strip().lower()
    clean_oid = str(owner_user_id or "").strip().lower()

    if (
        eval_ctx != "AUTHENTICATED_PATIENT" or
        clean_oid in ("", "none", "n8n_pipeline_agent", "system", "anonymous", "mock_owner", "test_owner") or
        clean_pid in ("", "none") or
        any(clean_pid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
        any(clean_oid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
        analysis_data.get("synthetic_exposures") is not None
    ):
        logger.info(
            f"[Neo4j Guard] Blocked synthetic/unverified analysis ({analysis_data.get('analysis_id')}) "
            f"for patient '{patient_id}' from graph sync."
        )
        return {
            "synced": False,
            "blocked": True,
            "reason": "SYNTHETIC_FIXTURE_BLOCKED",
            "message": "Direct Neo4j graph sync blocked for synthetic or unverified evaluation context."
        }

    owner_id = owner_user_id
    settings = get_settings()

    analysis_id = str(analysis_data.get("analysis_id"))
    det_hash = str(analysis_data.get("determinism_hash", ""))
    timestamp = str(analysis_data.get("analysis_timestamp", ""))
    recon_id = analysis_data.get("reconciliation_id")
    total_active = int(analysis_data.get("total_active_interactions_detected", 0))
    total_verified = int(analysis_data.get("total_verified_findings", 0))
    total_not_found = int(analysis_data.get("total_not_found_pairs", 0))
    disclaimer = str(analysis_data.get("overall_safety_disclaimer", ""))
    eval_context = str(analysis_data.get("evaluation_context", "AUTHENTICATED_PATIENT"))

    evaluated_exposure_ids = [str(eid) for eid in analysis_data.get("evaluated_exposure_ids", []) if eid]
    ddi_findings = analysis_data.get("ddi_findings", [])
    dfi_findings = analysis_data.get("dfi_findings", [])
    drug_disease_findings = analysis_data.get("drug_disease_findings", [])

    synced_interactions = 0
    synced_exposures = 0

    try:
        with driver.session(database=settings.neo4j_database) as session:
            # 1. Merge Patient node (Tenant-Scoped)
            session.run(
                """
                MERGE (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                ON CREATE SET p.created_at = datetime()
                """,
                patient_id=patient_id,
                owner_id=owner_id
            )

            # 2. Merge PatientInteractionAnalysis node (Tenant-Scoped)
            session.run(
                """
                MERGE (pia:PatientInteractionAnalysis {analysis_id: $analysis_id, owner_user_id: $owner_id})
                ON CREATE SET
                    pia.patient_id = $patient_id,
                    pia.determinism_hash = $determinism_hash,
                    pia.analysis_timestamp = $analysis_timestamp,
                    pia.reconciliation_id = $reconciliation_id,
                    pia.total_active_interactions_detected = $total_active,
                    pia.total_verified_findings = $total_verified,
                    pia.total_not_found_pairs = $total_not_found,
                    pia.overall_safety_disclaimer = $disclaimer,
                    pia.evaluation_context = $eval_context,
                    pia.created_at = datetime()
                ON MATCH SET
                    pia.determinism_hash = $determinism_hash,
                    pia.total_active_interactions_detected = $total_active,
                    pia.total_verified_findings = $total_verified,
                    pia.total_not_found_pairs = $total_not_found,
                    pia.evaluation_context = $eval_context,
                    pia.updated_at = datetime()
                """,
                analysis_id=analysis_id,
                owner_id=owner_id,
                patient_id=patient_id,
                determinism_hash=det_hash,
                analysis_timestamp=timestamp,
                reconciliation_id=recon_id,
                total_active=total_active,
                total_verified=total_verified,
                total_not_found=total_not_found,
                disclaimer=disclaimer,
                eval_context=eval_context
            )

            # 3. Link (Patient)-[:HAS_ANALYSIS]->(PatientInteractionAnalysis)
            session.run(
                """
                MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id})
                MATCH (pia:PatientInteractionAnalysis {analysis_id: $analysis_id, owner_user_id: $owner_id})
                MERGE (p)-[r:HAS_ANALYSIS]->(pia)
                ON CREATE SET r.created_at = datetime()
                """,
                patient_id=patient_id,
                owner_id=owner_id,
                analysis_id=analysis_id
            )

            # 4. Link (PatientInteractionAnalysis)-[:EVALUATED_EXPOSURE]->(MedicationExposure)
            for exp_id in evaluated_exposure_ids:
                res_exp = session.run(
                    """
                    MATCH (pia:PatientInteractionAnalysis {analysis_id: $analysis_id, owner_user_id: $owner_id})
                    MATCH (me:MedicationExposure {exposure_id: $exposure_id, owner_user_id: $owner_id})
                    MERGE (pia)-[r:EVALUATED_EXPOSURE]->(me)
                    ON CREATE SET r.created_at = datetime()
                    RETURN count(r) as c
                    """,
                    analysis_id=analysis_id,
                    owner_id=owner_id,
                    exposure_id=exp_id
                )
                rec = res_exp.single()
                if rec and rec["c"] > 0:
                    synced_exposures += 1

            # 5. Process Findings -> Shared Concept Layer & (pia)-[:IDENTIFIED_INTERACTION]->(i)
            all_findings = []
            for f in ddi_findings:
                all_findings.append(("ddi", f))
            for f in dfi_findings:
                all_findings.append(("dfi", f))
            for f in drug_disease_findings:
                all_findings.append(("drug_disease", f))

            for itype, finding in all_findings:
                ev = finding.get("evidence") or {}
                iid = ev.get("interaction_id") or finding.get("interaction_id")
                if not iid:
                    if itype == "ddi":
                        d1 = _slugify_name(finding.get("drug_a_standardized") or finding.get("drug_a") or "")
                        d2 = _slugify_name(finding.get("drug_b_standardized") or finding.get("drug_b") or "")
                        pair = sorted([d1, d2])
                        iid = f"ddi_{pair[0]}_{pair[1]}"
                    elif itype == "dfi":
                        d = _slugify_name(finding.get("drug_standardized") or finding.get("drug") or "")
                        f_name = _slugify_name(finding.get("food") or "")
                        iid = f"dfi_{d}_{f_name}"
                    else:
                        d = _slugify_name(finding.get("drug_standardized") or finding.get("drug") or "")
                        dis = _slugify_name(finding.get("disease") or "")
                        iid = f"ddis_{d}_{dis}"

                severity = finding.get("clinical_severity") or ev.get("clinical_severity") or "unknown"
                mechanism = ev.get("mechanism") or ""
                detected = bool(finding.get("interaction_detected", False))

                # A. Merge Shared Concept Node: (:Interaction) - Tenant Agnostic!
                session.run(
                    """
                    MERGE (i:Interaction {interaction_id: $iid})
                    ON CREATE SET
                        i.interaction_type = $itype,
                        i.severity = $severity,
                        i.clinical_severity = $severity,
                        i.mechanism = $mechanism,
                        i.created_at = datetime()
                    ON MATCH SET
                        i.severity = coalesce($severity, i.severity),
                        i.mechanism = coalesce($mechanism, i.mechanism)
                    """,
                    iid=iid,
                    itype=itype,
                    severity=severity,
                    mechanism=mechanism
                )

                # B. If evidence attached, merge (:InteractionEvidence) and (:EvidenceSource)
                eid = ev.get("evidence_id")
                if eid:
                    sid = _slugify_name(ev.get("source_organization") or ev.get("source_name") or "unknown_source")
                    session.run(
                        """
                        MERGE (es:EvidenceSource {source_id: $sid})
                        ON CREATE SET
                            es.name = $source_name,
                            es.organization = $source_org,
                            es.document_title = $doc_title,
                            es.created_at = datetime()
                        """,
                        sid=sid,
                        source_name=ev.get("source_name") or sid,
                        source_org=ev.get("source_organization") or "",
                        doc_title=ev.get("source_document_title") or ""
                    )

                    session.run(
                        """
                        MERGE (ie:InteractionEvidence {evidence_id: $eid})
                        ON CREATE SET
                            ie.interaction_id = $iid,
                            ie.validation_status = $val_status,
                            ie.source_record_status = $src_status,
                            ie.clinical_evidence_status = $clin_status,
                            ie.evidence_quality = $quality,
                            ie.evidence_type = $etype,
                            ie.evidence_summary = $summary,
                            ie.source_name = $src_name,
                            ie.source_url = $src_url,
                            ie.source_identifier = $src_id,
                            ie.created_at = datetime()
                        """,
                        eid=eid,
                        iid=iid,
                        val_status=ev.get("validation_status") or finding.get("validation_status") or "UNKNOWN",
                        src_status=ev.get("source_record_status") or finding.get("source_record_status") or "VERIFIED",
                        clin_status=ev.get("clinical_evidence_status") or finding.get("clinical_evidence_status") or "REVIEW_REQUIRED",
                        quality=ev.get("evidence_quality") or finding.get("evidence_quality") or "MODERATE",
                        etype=ev.get("evidence_type") or "unspecified",
                        summary=ev.get("evidence_summary") or "",
                        src_name=ev.get("source_name") or "",
                        src_url=ev.get("source_url"),
                        src_id=ev.get("source_identifier") or ""
                    )

                    session.run(
                        """
                        MATCH (i:Interaction {interaction_id: $iid})
                        MATCH (ie:InteractionEvidence {evidence_id: $eid})
                        MERGE (i)-[:SUPPORTED_BY]->(ie)
                        """,
                        iid=iid,
                        eid=eid
                    )

                    session.run(
                        """
                        MATCH (ie:InteractionEvidence {evidence_id: $eid})
                        MATCH (es:EvidenceSource {source_id: $sid})
                        MERGE (ie)-[:DERIVED_FROM]->(es)
                        """,
                        eid=eid,
                        sid=sid
                    )

                # C. Link Concept Entities (Medicine, Food, Disease)
                if itype == "ddi":
                    d1_name = finding.get("drug_a_standardized") or finding.get("drug_a")
                    d2_name = finding.get("drug_b_standardized") or finding.get("drug_b")
                    if d1_name:
                        session.run(
                            """
                            MERGE (m:Medicine {name: $name})
                            WITH m MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_DRUG]->(m)
                            """,
                            name=d1_name.lower().strip(),
                            iid=iid
                        )
                    if d2_name:
                        session.run(
                            """
                            MERGE (m:Medicine {name: $name})
                            WITH m MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_DRUG]->(m)
                            """,
                            name=d2_name.lower().strip(),
                            iid=iid
                        )
                elif itype == "dfi":
                    d_name = finding.get("drug_standardized") or finding.get("drug")
                    f_name = finding.get("food")
                    if d_name:
                        session.run(
                            """
                            MERGE (m:Medicine {name: $name})
                            WITH m MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_DRUG]->(m)
                            """,
                            name=d_name.lower().strip(),
                            iid=iid
                        )
                    if f_name:
                        session.run(
                            """
                            MERGE (f:Food {name: $name})
                            WITH f MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_FOOD]->(f)
                            """,
                            name=f_name.lower().strip(),
                            iid=iid
                        )
                elif itype == "drug_disease":
                    d_name = finding.get("drug_standardized") or finding.get("drug")
                    dis_name = finding.get("disease")
                    if d_name:
                        session.run(
                            """
                            MERGE (m:Medicine {name: $name})
                            WITH m MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_DRUG]->(m)
                            """,
                            name=d_name.lower().strip(),
                            iid=iid
                        )
                    if dis_name:
                        session.run(
                            """
                            MERGE (d:Disease {name: $name})
                            WITH d MATCH (i:Interaction {interaction_id: $iid})
                            MERGE (i)-[:INTERACTING_DISEASE]->(d)
                            """,
                            name=dis_name.strip(),
                            iid=iid
                        )

                # D. Link (PatientInteractionAnalysis)-[:IDENTIFIED_INTERACTION]->(Interaction)
                session.run(
                    """
                    MATCH (pia:PatientInteractionAnalysis {analysis_id: $analysis_id, owner_user_id: $owner_id})
                    MATCH (i:Interaction {interaction_id: $iid})
                    MERGE (pia)-[r:IDENTIFIED_INTERACTION]->(i)
                    ON CREATE SET r.created_at = datetime(), r.interaction_detected = $detected
                    ON MATCH SET r.interaction_detected = $detected
                    """,
                    analysis_id=analysis_id,
                    owner_id=owner_id,
                    iid=iid,
                    detected=detected
                )
                synced_interactions += 1

        logger.info(
            f"[Neo4j] Successfully synced analysis {analysis_id} for patient {patient_id} "
            f"({synced_exposures} exposures, {synced_interactions} interaction links)"
        )
        return {
            "synced": True,
            "analysis_id": analysis_id,
            "exposures_linked": synced_exposures,
            "interactions_linked": synced_interactions
        }
    except Exception as exc:
        logger.error(f"[Neo4j Analysis Sync Error] {exc}")
        return {"synced": False, "error": str(exc)}


async def get_patient_interaction_graph_provenance(
    patient_id: str,
    owner_user_id: str
) -> Dict[str, Any]:
    """
    Retrieves tenant-scoped graph provenance for a patient:
      - Latest :PatientInteractionAnalysis node linked via (Patient)-[:HAS_ANALYSIS]->(pia)
      - Linked :MedicationExposure nodes via (pia)-[:EVALUATED_EXPOSURE]->(me)
      - Linked :Interaction nodes via (pia)-[rel:IDENTIFIED_INTERACTION]->(i)
      - Associated :InteractionEvidence and :EvidenceSource
    Strictly tenant-scoped by owner_user_id and patient_id.
    """
    driver = get_neo4j_driver()
    if not driver:
        return {
            "has_graph_provenance": False,
            "analysis_id": None,
            "exposures": [],
            "interactions": [],
            "source": "neo4j_unavailable"
        }

    clean_pid = str(patient_id or "").strip()
    clean_oid = str(owner_user_id or "").strip()
    disallowed_owners = {"n8n_pipeline_agent", "mock_owner", "test_owner", "unknown", "none", "null", "system", "anonymous"}
    if not clean_pid or not clean_oid or clean_oid.lower() in disallowed_owners:
        return {
            "has_graph_provenance": False,
            "analysis_id": None,
            "exposures": [],
            "interactions": [],
            "source": "invalid_or_disallowed_owner"
        }

    settings = get_settings()
    try:
        with driver.session(database=settings.neo4j_database) as session:
            cypher_query = """
            MATCH (p:Patient {id: $patient_id, owner_user_id: $owner_id})
            OPTIONAL MATCH (p)-[:HAS_ANALYSIS]->(pia:PatientInteractionAnalysis {owner_user_id: $owner_id})
            WITH p, pia ORDER BY pia.analysis_timestamp DESC LIMIT 1
            OPTIONAL MATCH (pia)-[:EVALUATED_EXPOSURE]->(me:MedicationExposure {owner_user_id: $owner_id})
            OPTIONAL MATCH (pia)-[rel:IDENTIFIED_INTERACTION]->(i:Interaction)
            OPTIONAL MATCH (i)-[:SUPPORTED_BY]->(ie:InteractionEvidence)
            RETURN
                pia.analysis_id as analysis_id,
                pia.analysis_timestamp as analysis_timestamp,
                pia.evaluation_context as evaluation_context,
                pia.total_active_interactions_detected as total_active,
                pia.total_verified_findings as total_verified,
                collect(DISTINCT {
                    exposure_id: me.exposure_id,
                    raw_name: me.raw_name,
                    standardized_name: me.standardized_name,
                    medication_status: me.medication_status,
                    dose_and_frequency: me.dose_and_frequency
                }) as exposures,
                collect(DISTINCT {
                    interaction_id: i.interaction_id,
                    interaction_type: i.interaction_type,
                    clinical_severity: i.clinical_severity,
                    mechanism: i.mechanism,
                    detected: rel.interaction_detected,
                    evidence_id: ie.evidence_id,
                    source_name: ie.source_name,
                    source_url: ie.source_url,
                    clinical_evidence_status: ie.clinical_evidence_status,
                    evidence_quality: ie.evidence_quality
                }) as interactions
            """
            result = session.run(cypher_query, patient_id=clean_pid, owner_id=clean_oid)
            record = result.single()
            if not record or not record.get("analysis_id"):
                return {
                    "has_graph_provenance": False,
                    "analysis_id": None,
                    "exposures": [],
                    "interactions": [],
                    "source": "neo4j_no_analysis_found"
                }

            exposures = [e for e in (record.get("exposures") or []) if e and e.get("exposure_id")]
            interactions = [i for i in (record.get("interactions") or []) if i and i.get("interaction_id")]

            return {
                "has_graph_provenance": True,
                "analysis_id": record.get("analysis_id"),
                "analysis_timestamp": record.get("analysis_timestamp"),
                "evaluation_context": record.get("evaluation_context"),
                "total_active_interactions": record.get("total_active", 0),
                "total_verified_findings": record.get("total_verified", 0),
                "exposures": exposures,
                "interactions": interactions,
                "source": "neo4j"
            }
    except Exception as exc:
        logger.warning(f"[Neo4j Graph Provenance Warning] Failed querying for patient {clean_pid}: {exc}")
        return {
            "has_graph_provenance": False,
            "analysis_id": None,
            "exposures": [],
            "interactions": [],
            "source": f"neo4j_error: {str(exc)}"
        }



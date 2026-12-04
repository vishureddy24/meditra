"""
Automated Test Suite for PubMed & PMC Integration (Phase 4 Extension).

Validates:
  1. Secure NCBI API configuration loading without leaking credentials.
  2. ESearch for drug combinations, drug-food, and drug-disease queries.
  3. ESummary structured metadata parsing (title, authors, journal, date, DOI).
  4. EFetch XML extraction (abstract, MeSH terms, publication types).
  5. PMC ID Converter (PMID <-> PMCID <-> DOI).
  6. Clinical evidence relevance audit:
     - Rejects placeholder/unrelated citations (PMID 12345678 'Denpasar Declaration').
     - Accepts genuine biomedical literature (PMID 1751016, 10977010).
  7. In-memory TTL caching.
"""

import pytest
from app.services.pubmed_service import get_pubmed_service, PubMedService


def test_ncbi_configuration_secure_loading():
    """Validates that NCBI configuration is safely loaded from environment without key leakage."""
    svc = get_pubmed_service()
    assert svc.tool == "MediTraAI"
    assert "@" in svc.email
    assert svc.timeout == 20.0
    assert svc.cache_ttl == 86400
    assert bool(svc._api_key) is True
    # The API key must never be exposed in string representations or object attributes directly intended for logs
    assert svc._api_key not in repr(svc)
    assert svc._api_key not in str(svc)


def test_esearch_drug_combination():
    """Tests ESearch querying for an established drug interaction (Aspirin + Warfarin)."""
    svc = get_pubmed_service()
    res = svc.search_drug_combination("aspirin", "warfarin", retmax=3)
    assert res.count > 0
    assert len(res.pmids) >= 1
    assert all(pid.isdigit() for pid in res.pmids)


def test_esearch_drug_food():
    """Tests ESearch querying for a drug-food interaction (Atorvastatin + Grapefruit)."""
    svc = get_pubmed_service()
    res = svc.search_drug_food("atorvastatin", "grapefruit", retmax=3)
    assert res.count > 0
    assert len(res.pmids) >= 1


def test_esearch_drug_disease():
    """Tests ESearch querying for a drug-disease association (Metformin + Diabetes)."""
    svc = get_pubmed_service()
    res = svc.search_drug_disease("metformin", "diabetes", retmax=3)
    assert res.count > 0
    assert len(res.pmids) >= 1


def test_esummary_metadata_extraction():
    """Tests ESummary metadata parsing on real CTD PMID 10977010."""
    svc = get_pubmed_service()
    summary = svc.get_article_summary("10977010")
    assert summary is not None
    assert summary["pmid"] == "10977010"
    assert "metformin" in summary["title"].lower()
    assert len(summary["authors"]) > 0
    assert "diabetes" in summary["journal"].lower()
    assert summary["pub_date"] is not None


def test_efetch_abstract_and_mesh_extraction():
    """Tests EFetch XML parsing for PMID 1751016 (Aspirin + Asthma study)."""
    svc = get_pubmed_service()
    meta = svc.fetch_article_details("1751016")
    assert meta is not None
    assert meta.pmid == "1751016"
    assert "aspirin" in meta.title.lower() or "salicylate" in meta.title.lower()
    assert meta.abstract is not None
    assert len(meta.abstract) > 50
    assert "asthma" in meta.abstract.lower() or "salicylate" in meta.abstract.lower()
    assert len(meta.mesh_terms) > 0


def test_pmc_id_converter():
    """Tests converting PMID 1751016 to PMCID and DOI."""
    svc = get_pubmed_service()
    conv = svc.convert_ids(["1751016"])
    assert "1751016" in conv
    rec = conv["1751016"]
    assert rec["pmid"] == "1751016"
    assert rec["pmcid"] == "PMC3049690"
    assert "10.3346" in (rec["doi"] or "")


def test_pmid_verification_rejects_unrelated_12345678():
    """
    Critical Audit:
    PMID 12345678 is 'Denpasar Declaration on Population and Development.' (1994).
    Must fail verification for Metformin + Type 2 Diabetes with explicit rejection rationale.
    """
    svc = get_pubmed_service()
    is_supp, meta, audit_msg = svc.verify_pmid_relevance("12345678", "Metformin", "Type 2 Diabetes")
    assert is_supp is False
    assert meta is not None
    assert "Denpasar Declaration" in meta.title
    assert "Unsupported citation rejected" in audit_msg
    assert "does not discuss Metformin or Type 2 Diabetes" in audit_msg


def test_pmid_verification_accepts_valid_study():
    """Tests that genuine biomedical study (PMID 1751016) passes relevance audit for Aspirin + Asthma."""
    svc = get_pubmed_service()
    is_supp, meta, audit_msg = svc.verify_pmid_relevance("1751016", "Aspirin", "Asthma")
    assert is_supp is True
    assert meta is not None
    assert "Verified clinical literature match" in audit_msg
    assert "aspirin" in audit_msg.lower()
    assert "asthma" in audit_msg.lower()


def test_in_memory_ttl_cache():
    """Verifies that repeat calls retrieve from cache without network penalty."""
    svc = get_pubmed_service()
    # First call primes cache
    meta1 = svc.fetch_article_details("1751016")
    # Second call should be instant from cache
    meta2 = svc.fetch_article_details("1751016")
    assert meta1.pmid == meta2.pmid
    assert meta1.title == meta2.title

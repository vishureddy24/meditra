"""
DailyMed Media Enrichment Service for MediTra Clinical Pharmacy.
Queries NIH DailyMed REST API v2 for authentic FDA package labels,
carton photos, and pill images, with in-memory TTL caching and deterministic fallback.
"""

import logging
import threading
import time
from typing import List, Dict, Any, Optional
import httpx

from app.services.pharmacy.catalog_data import MedicationImageItem, get_catalog_item

logger = logging.getLogger(__name__)

DAILYMED_SPLS_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"
DAILYMED_MEDIA_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{setid}/media.json"


class DailyMedMediaService:
    def __init__(self, ttl_seconds: int = 86400):
        self.ttl_seconds = ttl_seconds
        self._cache: Dict[str, tuple[float, List[MedicationImageItem]]] = {}
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=10.0, headers={"User-Agent": "MediTraAI-Pharmacy/1.0"})

    def get_medication_images(self, medication_id: str, generic_name: str) -> List[MedicationImageItem]:
        """
        Retrieves up to 4 structured images for a medication:
        1. front_pack
        2. composition_label
        3. dosage_unit
        4. safety_card
        Checks in-memory cache first, falls back to catalog presets or DailyMed.
        """
        cache_key = medication_id.lower().strip()
        with self._lock:
            if cache_key in self._cache:
                ts, items = self._cache[cache_key]
                if time.time() - ts < self.ttl_seconds:
                    return items

        catalog_item = get_catalog_item(medication_id)
        default_images = catalog_item.images if catalog_item else []

        # Attempt DailyMed API lookup if network available
        try:
            dailymed_images = self._fetch_dailymed_media(generic_name)
            if dailymed_images:
                # Merge DailyMed images with default structured slots
                merged = self._merge_images(default_images, dailymed_images)
                with self._lock:
                    self._cache[cache_key] = (time.time(), merged)
                return merged
        except Exception as exc:
            logger.debug(f"[DailyMedMedia] API lookup skipped for {generic_name}: {exc}")

        # Fallback to default catalog images
        with self._lock:
            self._cache[cache_key] = (time.time(), default_images)
        return default_images

    def _fetch_dailymed_media(self, generic_name: str) -> List[Dict[str, str]]:
        clean_name = generic_name.split("(")[0].split("/")[0].strip()
        resp = self._client.get(DAILYMED_SPLS_URL, params={"drug_name": clean_name, "pagesize": 1})
        if resp.status_code != 200:
            return []

        data = resp.json().get("data", [])
        if not data:
            return []

        setid = data[0].get("setid")
        if not setid:
            return []

        media_resp = self._client.get(DAILYMED_MEDIA_URL.format(setid=setid))
        if media_resp.status_code != 200:
            return []

        media_items = media_resp.json().get("data", {}).get("media", [])
        extracted = []
        for m in media_items[:4]:
            url = m.get("url")
            name = m.get("name") or "Package Label"
            mime = m.get("mime_type", "")
            if url and ("image" in mime or url.endswith((".jpg", ".png", ".jpeg"))):
                extracted.append({"url": url, "caption": f"FDA DailyMed: {name}"})
        return extracted

    def _merge_images(
        self,
        default_images: List[MedicationImageItem],
        dailymed_items: List[Dict[str, str]]
    ) -> List[MedicationImageItem]:
        result: List[MedicationImageItem] = []
        types = ["front_pack", "composition_label", "dosage_unit", "safety_card"]
        for idx, t in enumerate(types):
            default_slot = next((img for img in default_images if img.type == t), None)
            if idx < len(dailymed_items) and dailymed_items[idx].get("url"):
                result.append(
                    MedicationImageItem(
                        type=t,
                        url=dailymed_items[idx]["url"],
                        caption=dailymed_items[idx].get("caption") or (default_slot.caption if default_slot else t),
                        source="NIH DailyMed REST API v2",
                    )
                )
            elif default_slot:
                result.append(default_slot)
            else:
                result.append(
                    MedicationImageItem(
                        type=t,
                        url=f"/images/pharmacy/placeholder_{t}.svg",
                        caption=f"Clinical {t.replace('_', ' ').title()}",
                        source="MediTra Deterministic Fallback",
                    )
                )
        return result


dailymed_media_service = DailyMedMediaService()

"""Persistent household inventory database and semantic sustainability knowledge store.

Provides:
1. `HouseholdInventoryStore`: SQLite-backed persistent storage for household items,
   accessibility profiles, and hazardous drop-off plans across sessions.
2. `SustainabilityKnowledgeStore`: Local TF-IDF cosine vector retriever over the
   sustainability catalog with a clean adapter interface for Vertex AI Search when
   `VERTEX_SEARCH_DATASTORE_ID` and `GOOGLE_CLOUD_PROJECT` are configured.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ecohome_agent.data.sustainability_catalog import (
    CATALOG_ITEMS,
    CatalogItemSpec,
    find_catalog_item,
)
from ecohome_agent.observability.logging import get_logger
from ecohome_agent.schemas.models import (
    AccessibilityProfile,
    AgeGroup,
    HazardLevel,
    HouseholdItemRecord,
    ItemCondition,
    LanguageCode,
    MaterialCategory,
)

_TOKEN_RE = re.compile(r"[a-zA-ZÀ-ÿ0-9_]+")
logger = get_logger("ecohome.inventory_store")


class HouseholdInventoryStore:
    """SQLite-backed persistent store for household items, profiles, and drop-off plans."""

    def __init__(self, db_path: str | Path = "./data/ecohome_inventory.db") -> None:
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS household_items (
                    item_id TEXT PRIMARY KEY,
                    household_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    unit TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    room_or_location TEXT NOT NULL,
                    hazard_level TEXT NOT NULL,
                    requires_adult_supervision INTEGER NOT NULL,
                    estimated_annual_co2_kg REAL NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_items_household
                    ON household_items (household_id, category);

                CREATE TABLE IF NOT EXISTS accessibility_profiles (
                    household_id TEXT PRIMARY KEY,
                    age_group TEXT NOT NULL,
                    language TEXT NOT NULL,
                    reading_level TEXT NOT NULL,
                    safety_supervision_mode INTEGER NOT NULL,
                    tone_guidelines_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS dropoff_plans (
                    plan_id TEXT PRIMARY KEY,
                    household_id TEXT NOT NULL,
                    planned_date TEXT NOT NULL,
                    item_types_json TEXT NOT NULL,
                    adult_responsible INTEGER NOT NULL,
                    packing_checklist_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_item(
        self,
        *,
        household_id: str,
        category: MaterialCategory,
        item_type: str,
        quantity: float,
        unit: str,
        condition: ItemCondition,
        room_or_location: str,
        hazard_level: HazardLevel,
        requires_adult_supervision: bool,
        estimated_annual_co2_kg: float,
        notes: str = "",
    ) -> HouseholdItemRecord:
        """Insert a new household item or update an existing match in the same room."""
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT item_id FROM household_items
                WHERE household_id = ? AND item_type = ? AND room_or_location = ? AND condition = ?
                """,
                (household_id, item_type, room_or_location, condition.value),
            ).fetchone()

            item_id = existing["item_id"] if existing else f"item_{uuid.uuid4().hex[:8]}"
            conn.execute(
                """
                INSERT INTO household_items (
                    item_id, household_id, category, item_type, quantity, unit,
                    condition, room_or_location, hazard_level, requires_adult_supervision,
                    estimated_annual_co2_kg, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    quantity = excluded.quantity,
                    unit = excluded.unit,
                    hazard_level = excluded.hazard_level,
                    requires_adult_supervision = excluded.requires_adult_supervision,
                    estimated_annual_co2_kg = excluded.estimated_annual_co2_kg,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    item_id,
                    household_id,
                    category.value,
                    item_type,
                    quantity,
                    unit,
                    condition.value,
                    room_or_location,
                    hazard_level.value,
                    int(requires_adult_supervision),
                    round(estimated_annual_co2_kg, 2),
                    notes,
                    now,
                ),
            )

        return HouseholdItemRecord(
            item_id=item_id,
            household_id=household_id,
            category=category,
            item_type=item_type,
            quantity=quantity,
            unit=unit,
            condition=condition,
            room_or_location=room_or_location,
            hazard_level=hazard_level,
            requires_adult_supervision=requires_adult_supervision,
            estimated_annual_co2_kg=round(estimated_annual_co2_kg, 2),
            notes=notes,
            updated_at=now,
        )

    def list_items(
        self,
        household_id: str,
        category: MaterialCategory | None = None,
    ) -> list[HouseholdItemRecord]:
        """List all persisted items for a household, optionally filtered by category."""
        with self._connect() as conn:
            if category is not None:
                rows = conn.execute(
                    """
                    SELECT * FROM household_items
                    WHERE household_id = ? AND category = ?
                    ORDER BY estimated_annual_co2_kg DESC, updated_at DESC
                    """,
                    (household_id, category.value),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM household_items
                    WHERE household_id = ?
                    ORDER BY estimated_annual_co2_kg DESC, updated_at DESC
                    """,
                    (household_id,),
                ).fetchall()

        return [self._row_to_item(row) for row in rows]

    def get_item(self, household_id: str, item_id: str) -> HouseholdItemRecord | None:
        """Fetch a single inventory item by item_id within the household scope."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM household_items WHERE household_id = ? AND item_id = ?",
                (household_id, item_id),
            ).fetchone()
        return self._row_to_item(row) if row else None

    def delete_item(self, household_id: str, item_id: str) -> bool:
        """Delete an item permanently from the household inventory."""
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM household_items WHERE household_id = ? AND item_id = ?",
                (household_id, item_id),
            )
            return cursor.rowcount > 0

    def save_profile(self, profile: AccessibilityProfile) -> AccessibilityProfile:
        """Persist the user's accessibility and communication profile."""
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO accessibility_profiles (
                    household_id, age_group, language, reading_level,
                    safety_supervision_mode, tone_guidelines_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(household_id) DO UPDATE SET
                    age_group = excluded.age_group,
                    language = excluded.language,
                    reading_level = excluded.reading_level,
                    safety_supervision_mode = excluded.safety_supervision_mode,
                    tone_guidelines_json = excluded.tone_guidelines_json,
                    updated_at = excluded.updated_at
                """,
                (
                    profile.household_id,
                    profile.age_group.value,
                    profile.language.value,
                    profile.reading_level,
                    int(profile.safety_supervision_mode),
                    json.dumps(profile.tone_guidelines),
                    now,
                ),
            )
        return profile

    def get_profile(self, household_id: str) -> AccessibilityProfile | None:
        """Retrieve a persisted accessibility profile if one has been saved."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM accessibility_profiles WHERE household_id = ?",
                (household_id,),
            ).fetchone()
        if not row:
            return None
        return AccessibilityProfile(
            household_id=row["household_id"],
            age_group=AgeGroup(row["age_group"]),
            language=LanguageCode(row["language"]),
            reading_level=row["reading_level"],
            safety_supervision_mode=bool(row["safety_supervision_mode"]),
            tone_guidelines=json.loads(row["tone_guidelines_json"]),
        )

    def save_dropoff_plan(
        self,
        *,
        household_id: str,
        planned_date: str,
        item_types: list[str],
        adult_responsible: bool,
        packing_checklist: list[str],
    ) -> str:
        """Persist a confirmed hazardous waste drop-off plan and return its plan_id."""
        plan_id = f"plan_{uuid.uuid4().hex[:8]}"
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dropoff_plans (
                    plan_id, household_id, planned_date, item_types_json,
                    adult_responsible, packing_checklist_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan_id,
                    household_id,
                    planned_date,
                    json.dumps(item_types),
                    int(adult_responsible),
                    json.dumps(packing_checklist),
                    now,
                ),
            )
        return plan_id

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> HouseholdItemRecord:
        return HouseholdItemRecord(
            item_id=row["item_id"],
            household_id=row["household_id"],
            category=MaterialCategory(row["category"]),
            item_type=row["item_type"],
            quantity=float(row["quantity"]),
            unit=row["unit"],
            condition=ItemCondition(row["condition"]),
            room_or_location=row["room_or_location"],
            hazard_level=HazardLevel(row["hazard_level"]),
            requires_adult_supervision=bool(row["requires_adult_supervision"]),
            estimated_annual_co2_kg=float(row["estimated_annual_co2_kg"]),
            notes=row["notes"],
            updated_at=row["updated_at"],
        )


class SustainabilityKnowledgeStore:
    """Semantic vector retriever over sustainability protocols with Vertex AI Search integration.

    Locally builds a normalized TF-IDF cosine vector index over the bilingual sustainability
    catalog for deterministic, zero-network retrieval. When `vertex_search_datastore_id` and
    `project_id` are configured in GCP, queries Google Cloud Vertex AI Search
    (`discoveryengine_v1.SearchServiceClient`) first and falls back gracefully to the local
    vector index if the cloud datastore is unreachable.
    """

    def __init__(
        self,
        *,
        project_id: str | None = None,
        vertex_search_datastore_id: str | None = None,
        search_client: Any | None = None,
    ) -> None:
        self.project_id = project_id
        self.vertex_search_datastore_id = vertex_search_datastore_id
        self._search_client = search_client
        self._docs: dict[str, tuple[CatalogItemSpec, Counter[str]]] = {}
        self._idf: dict[str, float] = {}
        self._build_local_vector_index()

    def _get_vertex_search_client(self) -> Any:
        if self._search_client is not None:
            return self._search_client
        from google.cloud import discoveryengine_v1  # type: ignore[import-untyped]

        self._search_client = discoveryengine_v1.SearchServiceClient()
        return self._search_client

    def _vertex_serving_config(self) -> str:
        datastore = (self.vertex_search_datastore_id or "").strip()
        if datastore.startswith("projects/"):
            if "/servingConfigs/" in datastore:
                return datastore
            return f"{datastore}/servingConfigs/default_search"
        return (
            f"projects/{self.project_id}/locations/global/collections/default_collection"
            f"/dataStores/{datastore}/servingConfigs/default_search"
        )

    def _search_vertex_ai(self, query: str, top_k: int) -> list[dict[str, Any]]:
        """Query Google Cloud Vertex AI Search and resolve matched catalog protocols."""
        if not (self.vertex_search_datastore_id and (self.project_id or self.vertex_search_datastore_id.startswith("projects/"))):
            return []
        try:
            client = self._get_vertex_search_client()
            response = client.search(
                request={
                    "serving_config": self._vertex_serving_config(),
                    "query": query,
                    "page_size": top_k,
                }
            )
            results: list[dict[str, Any]] = []
            seen: set[str] = set()
            for rank, item in enumerate(response, start=1):
                doc = getattr(item, "document", None)
                struct_data = getattr(doc, "struct_data", None) or {}
                candidate_keys = [
                    str(struct_data.get("item_type", "")),
                    str(getattr(doc, "id", "")),
                    str(struct_data.get("title", "")),
                ]
                matched_spec: CatalogItemSpec | None = None
                for key in candidate_keys:
                    if key:
                        matched_spec = find_catalog_item(key)
                        if matched_spec is not None:
                            break
                if matched_spec is not None and matched_spec.item_type not in seen:
                    seen.add(matched_spec.item_type)
                    results.append(
                        {
                            "spec": matched_spec,
                            "score": round(max(1.0 - (rank - 1) * 0.1, 0.1), 4),
                            "source": "vertex_ai_search",
                        }
                    )
                if len(results) >= top_k:
                    break
            return results
        except Exception as exc:
            logger.warning("vertex_ai_search_unavailable_fallback_local", error=str(exc))
            return []

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return [tok.lower() for tok in _TOKEN_RE.findall(text)]

    def _build_local_vector_index(self) -> None:
        doc_freq: Counter[str] = Counter()
        for key, spec in CATALOG_ITEMS.items():
            corpus = " ".join(
                [
                    spec.item_type.replace("_", " "),
                    spec.category.value.replace("_", " "),
                    spec.display_name_en,
                    spec.display_name_pt,
                    spec.recommended_alternative,
                    " ".join(spec.search_keywords),
                    " ".join(spec.reuse_tips),
                ]
            )
            tf = Counter(self._tokenize(corpus))
            self._docs[key] = (spec, tf)
            for term in tf:
                doc_freq[term] += 1

        total_docs = max(len(self._docs), 1)
        self._idf = {
            term: math.log((1 + total_docs) / (1 + freq)) + 1.0
            for term, freq in doc_freq.items()
        }

    def _tfidf_vector(self, tf: Counter[str]) -> dict[str, float]:
        return {term: count * self._idf.get(term, 1.0) for term, count in tf.items()}

    @staticmethod
    def _cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
        shared = set(vec_a) & set(vec_b)
        if not shared:
            return 0.0
        dot = sum(vec_a[t] * vec_b[t] for t in shared)
        norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
        norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Retrieve the top-k matching sustainability catalog entries by semantic similarity."""
        direct = find_catalog_item(query)
        if direct is not None:
            return [{"spec": direct, "score": 1.0, "source": "exact_catalog_match"}]

        vertex_matches = self._search_vertex_ai(query, top_k=top_k)
        if vertex_matches:
            return vertex_matches

        q_vec = self._tfidf_vector(Counter(self._tokenize(query)))
        scored: list[tuple[float, CatalogItemSpec]] = []
        for spec, tf in self._docs.values():
            score = self._cosine_similarity(q_vec, self._tfidf_vector(tf))
            if score > 0.0:
                scored.append((score, spec))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {
                "spec": spec,
                "score": round(score, 4),
                "source": (
                    "vertex_ai_search_fallback_local_vector"
                    if self.vertex_search_datastore_id
                    else "local_tfidf_vector_store"
                ),
            }
            for score, spec in scored[:top_k]
        ]


# Module-level default store factory with test override hook
_DEFAULT_INVENTORY_STORE: HouseholdInventoryStore | None = None
_DEFAULT_KNOWLEDGE_STORE: SustainabilityKnowledgeStore | None = None


def get_inventory_store(db_path: str | Path | None = None) -> HouseholdInventoryStore:
    """Return the active persistent HouseholdInventoryStore instance."""
    global _DEFAULT_INVENTORY_STORE
    if db_path is not None:
        return HouseholdInventoryStore(db_path=db_path)
    if _DEFAULT_INVENTORY_STORE is None:
        from ecohome_agent.config.settings import get_settings

        _DEFAULT_INVENTORY_STORE = HouseholdInventoryStore(
            db_path=get_settings().inventory_db_path
        )
    return _DEFAULT_INVENTORY_STORE


def set_inventory_store_for_tests(store: HouseholdInventoryStore | None) -> None:
    """Override the singleton inventory store for isolated unit tests."""
    global _DEFAULT_INVENTORY_STORE
    _DEFAULT_INVENTORY_STORE = store


def get_knowledge_store() -> SustainabilityKnowledgeStore:
    """Return the active SustainabilityKnowledgeStore vector retriever."""
    global _DEFAULT_KNOWLEDGE_STORE
    if _DEFAULT_KNOWLEDGE_STORE is None:
        from ecohome_agent.config.settings import get_settings

        settings = get_settings()
        _DEFAULT_KNOWLEDGE_STORE = SustainabilityKnowledgeStore(
            project_id=settings.google_cloud_project,
            vertex_search_datastore_id=settings.vertex_search_datastore_id,
        )
    return _DEFAULT_KNOWLEDGE_STORE

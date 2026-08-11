"""RDF Relation + Provenance (仕様書 §10, §11)。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

RELATION_PREDICATES = (
    "has_phenotype",
    "associated_with",
    "treated_by",
    "encodes",
    "interacts_with",
    "binds",
    "targeted_by",
    "component_of",
    "supports",
)


class Relation(BaseModel):
    subject: str
    predicate: str
    object: str
    subject_label: str = ""
    object_label: str = ""
    source: str
    source_id: str
    retrieved_at: str
    evidence_type: str
    reference: Optional[str] = None
    qualifier: Optional[str] = None

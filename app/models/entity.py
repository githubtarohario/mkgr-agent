"""Agent間でやり取りするEntity構造 (仕様書 §5)。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

EntityType = Literal["disease", "phenotype", "gene", "protein", "chemical", "drug", "publication"]


class Entity(BaseModel):
    entity_type: EntityType
    id: str
    label: str
    source: str
    extra: dict = {}

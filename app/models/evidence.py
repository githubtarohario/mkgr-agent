"""Evidence Level と Critic出力 (仕様書 §16, §17)。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

EvidenceLevel = Literal["E0", "E1", "E2", "E3", "E4", "E5"]

EVIDENCE_LEVEL_MEANING = {
    "E0": "根拠なし",
    "E1": "LLM推測のみ",
    "E2": "RDF/ontologyに関係あり",
    "E3": "文献による支持あり",
    "E4": "複数文献による支持",
    "E5": "臨床的・公的データによる強い支持",
}


class CriticVerdict(BaseModel):
    claim: str
    verified: bool
    confidence: float
    evidence_level: EvidenceLevel
    knowledge_source: str
    literature_support: bool
    evidence_count: int
    warnings: list[str] = []

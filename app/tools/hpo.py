"""hpo_search Tool (仕様書 §7.2)。"""
from __future__ import annotations

from app.tools.search_index import search


def hpo_search(query: str, limit: int = 10) -> list[dict]:
    """表現型名からHPO Entityを検索する。返却: [{"id": "HP:xxxx", "label": "...", "score": ...}]"""
    return search("phenotype", query, limit=limit)

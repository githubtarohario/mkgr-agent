"""hgnc_search Tool (仕様書 §7.3)。"""
from __future__ import annotations

from app.tools.search_index import search


def hgnc_search(query: str, limit: int = 10) -> list[dict]:
    """遺伝子シンボル/名称からHGNC Entityを検索する。返却: [{"id": "HGNC:xxxx", "label": "...", "score": ...}]"""
    return search("gene", query, limit=limit)

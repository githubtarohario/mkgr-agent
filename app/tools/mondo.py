"""mondo_search Tool (仕様書 §7.1)。"""
from __future__ import annotations

from app.tools.ja_alias import translate_disease_query
from app.tools.search_index import search


def mondo_search(query: str, limit: int = 10) -> list[dict]:
    """自然言語(日本語/英語)の疾患名からMONDO Entityを検索する。

    返却: [{"id": "MONDO:xxxx", "label": "...", "score": 0-100}]
    """
    translated = translate_disease_query(query)
    return search("disease", translated, limit=limit)

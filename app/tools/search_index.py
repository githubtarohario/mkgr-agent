"""build_rdf.py が生成した search_index.json (label/synonym由来のfuzzy検索用キャッシュ) のローダー。

この索引はRDFの複製ではなく、OBOラベル・シノニムから機械的に導出した検索用キャッシュに
過ぎない。医学的事実(関係・ID)は一切含まず、RDFへの入口(Entity検索)にのみ使う。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from rapidfuzz import fuzz, process

INDEX_PATH = Path(__file__).resolve().parents[1] / "graph" / "search_index.json"

_cache: dict | None = None

Category = Literal["disease", "phenotype", "gene"]


def _load() -> dict:
    global _cache
    if _cache is None:
        with open(INDEX_PATH, encoding="utf-8") as f:
            _cache = json.load(f)
    return _cache


def _flatten(category: Category) -> list[tuple[str, str, str]]:
    """(searchable_text, entity_id, label) の一覧を返す。ラベル自身とシノニム両方を含む。"""
    data = _load()[category]
    rows = []
    for eid, entry in data.items():
        label = entry["label"]
        rows.append((label, eid, label))
        for syn in entry.get("synonyms", []):
            rows.append((syn, eid, label))
    return rows


_flat_cache: dict[str, list[tuple[str, str, str]]] = {}


def search(category: Category, query: str, limit: int = 10, score_cutoff: float = 60.0) -> list[dict]:
    """ラベル・シノニムに対する fuzzy search。完全一致/ID指定は最優先で返す。"""
    query = query.strip()
    if not query:
        return []

    data = _load()[category]

    # ID直接指定 (例: "MONDO:0005147", "HP:0000001", "HGNC:1100")
    if query.upper() in data:
        entry = data[query.upper()]
        return [{"id": entry["id"], "label": entry["label"], "score": 100.0}]

    if category not in _flat_cache:
        _flat_cache[category] = _flatten(category)
    rows = _flat_cache[category]

    matches = process.extract(
        query,
        {i: text for i, (text, _, _) in enumerate(rows)},
        scorer=fuzz.WRatio,
        limit=limit * 4,
        score_cutoff=score_cutoff,
    )

    query_lower = query.lower()
    seen: dict[str, dict] = {}
    for text, score, idx in matches:
        _, eid, label = rows[idx]
        if text.lower() == query_lower:
            score = 100.0
        if eid not in seen or score > seen[eid]["score"]:
            seen[eid] = {"id": eid, "label": label, "score": round(float(score), 1)}

    results = sorted(seen.values(), key=lambda r: (-r["score"], len(r["label"])))
    return results[:limit]

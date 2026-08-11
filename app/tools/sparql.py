"""sparql_query Tool (仕様書 §7.4)。

LLMが勝手に医学的事実を生成するのではなく、LLM -> SPARQL生成 -> RDF -> 結果、という
経路を強制するための唯一の構造化検索インターフェース。読み取り専用 (SELECT/ASK/CONSTRUCT/
DESCRIBE のみ許可)。
"""
from __future__ import annotations

import re
from typing import Any

from app.graph.store import get_graph

_WRITE_KEYWORDS = re.compile(
    r"\b(INSERT|DELETE|LOAD|CLEAR|CREATE|DROP|COPY|MOVE|ADD)\b", re.IGNORECASE
)

PREFIXES = """
PREFIX medkg: <http://medkg.local/schema#>
PREFIX obo: <http://purl.obolibrary.org/obo/>
PREFIX hgnc: <http://identifiers.org/hgnc/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""


class SparqlSafetyError(ValueError):
    pass


def _term_to_value(term) -> Any:
    if term is None:
        return None
    return str(term)


def sparql_query(query: str, prepend_prefixes: bool = True) -> dict:
    """SPARQLを実行しJSON化可能な結果を返す。

    Returns:
        {"query": str, "columns": list[str], "rows": list[dict], "row_count": int}
    """
    if _WRITE_KEYWORDS.search(query):
        raise SparqlSafetyError("Write operations are not allowed. RDF store is read-only at runtime.")

    full_query = (PREFIXES + "\n" + query) if prepend_prefixes else query
    g = get_graph()
    result = g.query(full_query)

    if result.type == "ASK":
        return {"query": query, "columns": ["ask"], "rows": [{"ask": bool(result.askAnswer)}], "row_count": 1}

    columns = [str(v) for v in (result.vars or [])]
    rows = []
    for row in result:
        rows.append({col: _term_to_value(row[col]) for col in columns})
    return {"query": query, "columns": columns, "rows": rows, "row_count": len(rows)}

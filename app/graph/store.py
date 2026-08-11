"""永続 Oxigraph ストア (rdf/oxigraph_store) への唯一のアクセスポイント。

RDF が正本であるという設計原則(仕様書 §2, §34)を守るため、Agent/Toolはこのモジュール
経由でのみ RDF にアクセスする。書き込みは build_rdf.py のみが行い、実行時は read-only。
"""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph
from rdflib.graph import DATASET_DEFAULT_GRAPH_ID

RDF_DIR = Path(__file__).resolve().parents[2] / "rdf"
STORE_PATH = RDF_DIR / "oxigraph_store"

_graph: Graph | None = None


class StoreNotBuiltError(RuntimeError):
    pass


def get_graph() -> Graph:
    global _graph
    if _graph is None:
        if not STORE_PATH.exists():
            raise StoreNotBuiltError(
                f"RDF store not found at {STORE_PATH}. Run `python -m app.graph.build_rdf` first."
            )
        g = Graph(store="Oxigraph", identifier=DATASET_DEFAULT_GRAPH_ID)
        g.open(str(STORE_PATH), create=False)
        _graph = g
    return _graph

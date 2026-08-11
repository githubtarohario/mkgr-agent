"""NetworkX -> GraphML 出力 (仕様書 §23, Gephi用)。"""
from __future__ import annotations

from pathlib import Path

import networkx as nx

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "output" / "graphml"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def export_graphml(G: nx.MultiDiGraph, root_id: str) -> str:
    """Gephi用にNode/Edge属性をGraphMLへシリアライズ可能な型(str/int/float/bool)へ正規化して出力する。"""
    H = nx.MultiDiGraph()
    for n, data in G.nodes(data=True):
        H.add_node(n, **{k: ("" if v is None else v) for k, v in data.items()})
    for u, v, data in G.edges(data=True):
        H.add_edge(u, v, **{k: ("" if val is None else val) for k, val in data.items()})

    filename = f"{root_id.replace(':', '_')}_subgraph.graphml"
    path = OUTPUT_DIR / filename
    nx.write_graphml(H, str(path))
    return str(path)

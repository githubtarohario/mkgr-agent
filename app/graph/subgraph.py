"""get_subgraph Tool (仕様書 §7, §22)。

get_subgraph(root="MONDO:xxxx", depth=3) のように、RootからRelation Predicateを
BFSでdepth分たどり、NetworkX MultiDiGraphを構築する。
"""
from __future__ import annotations

import networkx as nx
from rdflib import URIRef

from app.graph.ns import hgnc_uri, hp_uri, mondo_uri
from app.graph.rdf_to_networkx import RELATION_PREDICATES, node_info, relation_provenance
from app.graph.store import get_graph

MAX_NODES = 800


def _resolve_root_uri(root: str) -> URIRef:
    prefix = root.split(":")[0].upper()
    if prefix == "MONDO":
        return mondo_uri(root)
    if prefix == "HP":
        return hp_uri(root)
    if prefix == "HGNC":
        return hgnc_uri(root)
    raise ValueError(f"Unsupported root id namespace: {root}")


def get_subgraph(root: str, depth: int = 3, include_provenance: bool = True) -> nx.MultiDiGraph:
    """RootのEntity IDからdepth分のサブグラフをNetworkX MultiDiGraphとして返す。"""
    g = get_graph()
    root_uri = _resolve_root_uri(root)

    G = nx.MultiDiGraph()
    info = node_info(str(root_uri))
    G.add_node(str(root_uri), **info)

    frontier = {str(root_uri)}
    visited = {str(root_uri)}

    for _hop in range(depth):
        if not frontier or len(visited) >= MAX_NODES:
            break
        next_frontier: set[str] = set()
        for node_uri in frontier:
            for pred in RELATION_PREDICATES:
                for _s, _p, o in g.triples((URIRef(node_uri), URIRef(pred), None)):
                    obj_uri = str(o)
                    if obj_uri not in G:
                        G.add_node(obj_uri, **node_info(obj_uri))
                    predicate_name = pred.rsplit("#", 1)[-1]
                    edge_attrs = {"relation": predicate_name}
                    if include_provenance:
                        prov = relation_provenance(node_uri, pred, obj_uri)
                        if prov:
                            first = prov[0]
                            # NetworkX/JSON表現では edge の "source"/"target" はノード端点を指すため、
                            # Provenance上のデータ出所は "data_source" という別名で保持する。
                            edge_attrs["data_source"] = first.get("source", "")
                            edge_attrs["evidence_type"] = first.get("evidence_type", "")
                            edge_attrs["evidence_count"] = len(prov)
                    G.add_edge(node_uri, obj_uri, **edge_attrs)
                    if obj_uri not in visited:
                        visited.add(obj_uri)
                        next_frontier.add(obj_uri)
                        if len(visited) >= MAX_NODES:
                            break
                if len(visited) >= MAX_NODES:
                    break
            if len(visited) >= MAX_NODES:
                break
        frontier = next_frontier

    return G


def subgraph_to_dict(G: nx.MultiDiGraph) -> dict:
    nodes = [{"id": n, **d} for n, d in G.nodes(data=True)]
    edges = [{"source": u, "target": v, **d} for u, v, d in G.edges(data=True)]
    return {"nodes": nodes, "edges": edges}

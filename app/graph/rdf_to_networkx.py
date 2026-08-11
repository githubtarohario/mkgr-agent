"""RDF (Oxigraph store) -> NetworkX MultiDiGraph 変換ユーティリティ (仕様書 §21)。"""
from __future__ import annotations

import networkx as nx
from rdflib import RDF, RDFS, URIRef

from app.graph.ns import MEDKG
from app.graph.store import get_graph

TYPE_LABELS = {
    str(MEDKG.Disease): "Disease",
    str(MEDKG.Phenotype): "Phenotype",
    str(MEDKG.Gene): "Gene",
    str(MEDKG.Protein): "Protein",
    str(MEDKG.Chemical): "Chemical",
    str(MEDKG.Drug): "Drug",
    str(MEDKG.Publication): "Publication",
}

RELATION_PREDICATES = [
    str(MEDKG.has_phenotype),
    str(MEDKG.associated_with),
    str(MEDKG.encodes),
    str(MEDKG.interacts_with),
    str(MEDKG.binds),
    str(MEDKG.targeted_by),
    str(MEDKG.component_of),
]


def node_info(uri: str) -> dict:
    g = get_graph()

    ref = URIRef(uri)
    label = g.value(ref, RDFS.label)
    rdf_type = g.value(ref, RDF.type)
    source = g.value(ref, MEDKG.source)
    source_id = g.value(ref, MEDKG.sourceId)
    return {
        "id": str(source_id) if source_id else uri,
        "uri": uri,
        "label": str(label) if label else uri,
        "type": TYPE_LABELS.get(str(rdf_type), "Unknown"),
        "source": str(source) if source else "",
    }


def relation_provenance(subject_uri: str, predicate_uri: str, object_uri: str) -> list[dict]:
    """RDF reificationノードからProvenanceを引く。"""
    g = get_graph()
    results = []
    for rel_node in g.subjects(RDF.subject, URIRef(subject_uri)):
        if (rel_node, RDF.predicate, URIRef(predicate_uri)) not in g:
            continue
        if (rel_node, RDF.object, URIRef(object_uri)) not in g:
            continue
        prov = {"relation_uri": str(rel_node)}
        for p, label in (
            (MEDKG.source, "source"),
            (MEDKG.sourceId, "source_id"),
            (MEDKG.retrievedAt, "retrieved_at"),
            (MEDKG.evidenceType, "evidence_type"),
            (MEDKG.dataVersion, "data_version"),
        ):
            v = g.value(rel_node, p)
            if v:
                prov[label] = str(v)
        refs = [str(v) for v in g.objects(rel_node, MEDKG.reference)]
        if refs:
            prov["references"] = refs
        codes = [str(v) for v in g.objects(rel_node, MEDKG.evidenceCode)]
        if codes:
            prov["evidence_codes"] = codes
        results.append(prov)
    return results

"""RDF Namespace定義。

Entity(Disease/Phenotype/Gene 等)には各データソースの公式IRIを使う(仕様書§10注記)。
- MONDO/HPO: OBO PURL (http://purl.obolibrary.org/obo/MONDO_xxxxxxx)
- HGNC: identifiers.org (MONDOのhas_material_basis_in_germline_mutation_inが使う形式に合わせる)

MEDKG 名前空間は、本プロジェクト独自の関係(predicate)・クラス・Provenance用語のみに使う。
"""
from __future__ import annotations

from rdflib import Namespace

OBO = Namespace("http://purl.obolibrary.org/obo/")
HGNC_NS = Namespace("http://identifiers.org/hgnc/")
MEDKG = Namespace("http://medkg.local/schema#")


def mondo_uri(mondo_id: str):
    return OBO[mondo_id.replace(":", "_")]


def hp_uri(hp_id: str):
    return OBO[hp_id.replace(":", "_")]


def hgnc_uri(hgnc_id: str):
    num = hgnc_id.split(":")[-1]
    return HGNC_NS[num]


def normalize_xref(xref_id: str) -> str:
    """MONDO xref 表記をHPOA disease_id表記に揃える (Orphanet:x -> ORPHA:x)。"""
    if xref_id.startswith("Orphanet:"):
        return "ORPHA:" + xref_id.split(":", 1)[1]
    return xref_id

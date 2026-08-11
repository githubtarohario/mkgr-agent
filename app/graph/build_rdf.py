"""MONDO + HPO + HGNC + phenotype.hpoa から RDF (正本) を構築する。

仕様書 §8-11 に基づき、Disease / Phenotype / Gene Entity と
has_phenotype / associated_with Relation を Provenance 付きで生成する。

出力:
    rdf/disease.ttl        MONDO Disease Entity
    rdf/phenotype.ttl      HPO Phenotype Entity
    rdf/gene.ttl           HGNC Gene Entity
    rdf/integrated.nt      上記 + Relation (Provenance付き) の統合ストア (N-Triples, SPARQL実行用)
    app/graph/search_index.json  ラベル/シノニムのfuzzy検索用インデックス (RDFの複製ではなく派生キャッシュ)

Disease-Gene関係は MONDO の `has_material_basis_in_germline_mutation_in` (単一遺伝子疾患の
germline mutation basis) のみを採用する。HGNCのomim_id(遺伝子側のOMIM番号)とMONDOの
xref OMIM(疾患側のOMIM番号)は別の名前空間であり、数値が近い/一致しても疾患-遺伝子関係の
根拠にはならないため、意図的にブリッジしない(ハルシネーション防止)。
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from pathlib import Path

from rdflib import Graph, Literal, RDF, RDFS, URIRef
from rdflib.namespace import XSD

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.graph.ns import MEDKG, OBO, hgnc_uri, hp_uri, mondo_uri, normalize_xref  # noqa: E402
from app.graph.obo_parser import get_header, iter_terms  # noqa: E402

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
RDF_DIR = Path(__file__).resolve().parents[2] / "rdf"

DISEASE_XREF_PREFIXES = ("OMIM", "Orphanet", "DOID", "ICD10CM", "ICD10WHO", "MESH", "UMLS", "NCIT")
PHENOTYPE_XREF_PREFIXES = ("UMLS", "SNOMEDCT_US", "MSH")

MAX_REFERENCES_PER_EDGE = 8


def _rel_uri(subject: str, predicate: str, obj: str, extra: str = "") -> URIRef:
    digest = hashlib.md5(f"{subject}|{predicate}|{obj}|{extra}".encode("utf-8")).hexdigest()[:20]
    return URIRef(f"urn:medkg:rel:{digest}")


def build_disease_graph() -> tuple[Graph, dict[str, str], dict[str, dict]]:
    """MONDOを読み込み、(Graph, xref_index[normalized_xref -> MONDO:id], search_entries) を返す。"""
    g = Graph()
    g.bind("medkg", MEDKG)
    g.bind("obo", OBO)
    header = get_header(str(DATA_DIR / "mondo" / "mondo.obo"))
    data_version = header.get("data-version", "")

    xref_index: dict[str, str] = {}
    search_entries: dict[str, dict] = {}
    n = 0
    for term in iter_terms(str(DATA_DIR / "mondo" / "mondo.obo")):
        if term.is_obsolete or not term.id.startswith("MONDO:"):
            continue
        n += 1
        uri = mondo_uri(term.id)
        g.add((uri, RDF.type, MEDKG.Disease))
        g.add((uri, RDFS.label, Literal(term.name)))
        g.add((uri, MEDKG.sourceId, Literal(term.id)))
        g.add((uri, MEDKG.source, Literal("MONDO")))
        g.add((uri, MEDKG.dataVersion, Literal(data_version)))
        if term.definition:
            g.add((uri, MEDKG.definition, Literal(term.definition)))
        for x in term.xrefs:
            if x.id.split(":")[0] in DISEASE_XREF_PREFIXES:
                g.add((uri, MEDKG.xref, Literal(x.id)))
            norm = normalize_xref(x.id)
            xref_index.setdefault(norm, term.id)
        search_entries[term.id] = {"id": term.id, "label": term.name, "synonyms": term.synonyms}

    print(f"  MONDO disease terms: {n}, xref bridge keys: {len(xref_index)}")
    return g, xref_index, search_entries


def build_phenotype_graph() -> tuple[Graph, dict]:
    g = Graph()
    g.bind("medkg", MEDKG)
    g.bind("obo", OBO)
    header = get_header(str(DATA_DIR / "hpo" / "hp.obo"))
    data_version = header.get("data-version", "")

    search_entries: dict[str, dict] = {}
    n = 0
    for term in iter_terms(str(DATA_DIR / "hpo" / "hp.obo")):
        if term.is_obsolete or not term.id.startswith("HP:"):
            continue
        n += 1
        uri = hp_uri(term.id)
        g.add((uri, RDF.type, MEDKG.Phenotype))
        g.add((uri, RDFS.label, Literal(term.name)))
        g.add((uri, MEDKG.sourceId, Literal(term.id)))
        g.add((uri, MEDKG.source, Literal("HPO")))
        g.add((uri, MEDKG.dataVersion, Literal(data_version)))
        if term.definition:
            g.add((uri, MEDKG.definition, Literal(term.definition)))
        for x in term.xrefs:
            if x.id.split(":")[0] in PHENOTYPE_XREF_PREFIXES:
                g.add((uri, MEDKG.xref, Literal(x.id)))
        search_entries[term.id] = {"id": term.id, "label": term.name, "synonyms": term.synonyms}

    print(f"  HPO phenotype terms: {n}")
    return g, search_entries


def build_gene_graph() -> tuple[Graph, dict[str, str], dict]:
    """HGNCを読み込み、(Graph, hgnc_num_index[HGNC:id -> True], search_entries) を返す。"""
    g = Graph()
    g.bind("medkg", MEDKG)

    search_entries: dict[str, dict] = {}
    known_ids: set[str] = set()
    n = 0
    with open(DATA_DIR / "hgnc" / "hgnc_complete_set.txt", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            if row.get("status") != "Approved":
                continue
            hgnc_id = row["hgnc_id"]  # "HGNC:1100"
            symbol = row["symbol"]
            uri = hgnc_uri(hgnc_id)
            known_ids.add(hgnc_id)
            n += 1
            g.add((uri, RDF.type, MEDKG.Gene))
            g.add((uri, RDFS.label, Literal(symbol)))
            g.add((uri, MEDKG.sourceId, Literal(hgnc_id)))
            g.add((uri, MEDKG.source, Literal("HGNC")))
            g.add((uri, MEDKG.symbol, Literal(symbol)))
            if row.get("name"):
                g.add((uri, MEDKG.fullName, Literal(row["name"])))
            if row.get("locus_type"):
                g.add((uri, MEDKG.locusType, Literal(row["locus_type"])))
            if row.get("entrez_id"):
                g.add((uri, MEDKG.entrezId, Literal(row["entrez_id"])))
            for omim in filter(None, (row.get("omim_id") or "").split("|")):
                g.add((uri, MEDKG.omimGeneId, Literal(omim)))
            for uniprot in filter(None, (row.get("uniprot_ids") or "").split("|")):
                g.add((uri, MEDKG.uniprotId, Literal(uniprot)))
            synonyms = [s for s in (row.get("alias_symbol") or "").split("|") if s]
            search_entries[hgnc_id] = {"id": hgnc_id, "label": symbol, "synonyms": synonyms}

    print(f"  HGNC approved genes: {n}")
    return g, known_ids, search_entries


def build_has_phenotype_relations(xref_index: dict[str, str], hpoa_version: str) -> Graph:
    g = Graph()
    g.bind("medkg", MEDKG)

    edges: dict[tuple[str, str], dict] = {}
    total = 0
    matched = 0
    with open(DATA_DIR / "hpo" / "phenotype.hpoa", encoding="utf-8") as f:
        for _ in range(4):
            next(f)
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            total += 1
            if row.get("aspect") != "P":
                continue
            disease_id = row["database_id"]
            mondo_id = xref_index.get(disease_id)
            if not mondo_id:
                continue
            matched += 1
            hpo_id = row["hpo_id"]
            key = (mondo_id, hpo_id)
            entry = edges.setdefault(
                key,
                {
                    "disease_source_id": disease_id,
                    "references": [],
                    "evidence_codes": set(),
                    "frequencies": set(),
                },
            )
            ref = row.get("reference") or ""
            if ref and ref not in entry["references"] and len(entry["references"]) < MAX_REFERENCES_PER_EDGE:
                entry["references"].append(ref)
            if row.get("evidence"):
                entry["evidence_codes"].add(row["evidence"])
            if row.get("frequency"):
                entry["frequencies"].add(row["frequency"])

    for (mondo_id, hpo_id), entry in edges.items():
        subj = mondo_uri(mondo_id)
        obj = hp_uri(hpo_id)
        g.add((subj, MEDKG.has_phenotype, obj))

        rel = _rel_uri(mondo_id, "has_phenotype", hpo_id, entry["disease_source_id"])
        g.add((rel, RDF.type, MEDKG.Relation))
        g.add((rel, RDF.subject, subj))
        g.add((rel, RDF.predicate, MEDKG.has_phenotype))
        g.add((rel, RDF.object, obj))
        g.add((rel, MEDKG.source, Literal("HPO")))
        g.add((rel, MEDKG.sourceId, Literal(entry["disease_source_id"])))
        g.add((rel, MEDKG.retrievedAt, Literal(hpoa_version)))
        g.add((rel, MEDKG.evidenceType, Literal("clinical_annotation")))
        for ref in entry["references"]:
            g.add((rel, MEDKG.reference, Literal(ref)))
        for code in entry["evidence_codes"]:
            g.add((rel, MEDKG.evidenceCode, Literal(code)))
        for freq in entry["frequencies"]:
            g.add((rel, MEDKG.frequency, Literal(freq)))

    print(f"  phenotype.hpoa rows: {total}, MONDO-bridged: {matched}, unique disease-phenotype edges: {len(edges)}")
    return g


def build_associated_with_relations(known_hgnc_ids: set[str]) -> Graph:
    """MONDO relationship has_material_basis_in_germline_mutation_in -> Disease-Gene edge。"""
    g = Graph()
    g.bind("medkg", MEDKG)

    n_rel = 0
    n_skipped = 0
    for term in iter_terms(str(DATA_DIR / "mondo" / "mondo.obo")):
        if term.is_obsolete or not term.id.startswith("MONDO:"):
            continue
        for rel in term.relationship:
            if rel.predicate != "has_material_basis_in_germline_mutation_in":
                continue
            if "identifiers.org/hgnc/" not in rel.target:
                continue
            num = rel.target.rstrip("/").split("/")[-1]
            hgnc_id = f"HGNC:{num}"
            if hgnc_id not in known_hgnc_ids:
                n_skipped += 1
                continue
            n_rel += 1
            subj = mondo_uri(term.id)
            obj = hgnc_uri(hgnc_id)
            g.add((subj, MEDKG.associated_with, obj))

            omim_ref = rel.qualifiers.get("source", "")
            rel_uri = _rel_uri(term.id, "associated_with", hgnc_id, omim_ref)
            g.add((rel_uri, RDF.type, MEDKG.Relation))
            g.add((rel_uri, RDF.subject, subj))
            g.add((rel_uri, RDF.predicate, MEDKG.associated_with))
            g.add((rel_uri, RDF.object, obj))
            g.add((rel_uri, MEDKG.source, Literal("MONDO")))
            g.add((rel_uri, MEDKG.sourceId, Literal(term.id)))
            g.add((rel_uri, MEDKG.evidenceType, Literal("ontology_curated_germline_mutation")))
            g.add((rel_uri, MEDKG.relationLabel, Literal("has_material_basis_in_germline_mutation_in")))
            if omim_ref:
                g.add((rel_uri, MEDKG.reference, Literal(omim_ref)))
            if rel.comment:
                g.add((rel_uri, MEDKG.geneSymbolHint, Literal(rel.comment)))

    print(f"  MONDO->HGNC germline-mutation relations: {n_rel} (skipped, unknown HGNC id: {n_skipped})")
    return g


def main() -> None:
    RDF_DIR.mkdir(exist_ok=True)
    t0 = time.time()

    print("[1/5] Building Disease graph (MONDO) ...")
    disease_g, xref_index, disease_search = build_disease_graph()

    print("[2/5] Building Phenotype graph (HPO) ...")
    phenotype_g, phenotype_search = build_phenotype_graph()

    print("[3/5] Building Gene graph (HGNC) ...")
    gene_g, known_hgnc_ids, gene_search = build_gene_graph()

    hpoa_header_version = "2026-06-23"  # phenotype.hpoa #version line
    print("[4/5] Building has_phenotype relations (phenotype.hpoa -> MONDO bridge) ...")
    hp_rel_g = build_has_phenotype_relations(xref_index, hpoa_header_version)

    print("[4.5/5] Building associated_with relations (MONDO germline mutation basis) ...")
    gene_rel_g = build_associated_with_relations(known_hgnc_ids)

    print("[5/5] Serializing ...")
    disease_g.serialize(destination=str(RDF_DIR / "disease.ttl"), format="turtle")
    phenotype_g.serialize(destination=str(RDF_DIR / "phenotype.ttl"), format="turtle")
    gene_g.serialize(destination=str(RDF_DIR / "gene.ttl"), format="turtle")

    integrated = Graph()
    for part in (disease_g, phenotype_g, gene_g, hp_rel_g, gene_rel_g):
        integrated += part
    integrated.serialize(destination=str(RDF_DIR / "integrated.nt"), format="nt")

    search_index = {
        "disease": disease_search,
        "phenotype": phenotype_search,
        "gene": gene_search,
    }
    with open(Path(__file__).resolve().parent / "search_index.json", "w", encoding="utf-8") as f:
        json.dump(search_index, f, ensure_ascii=False)

    print(f"Total triples in integrated store: {len(integrated)}")

    print("[6/6] Loading into persistent Oxigraph store (rdf/oxigraph_store) ...")
    load_oxigraph_store(integrated)

    print(f"Done in {round(time.time() - t0, 1)}s")


def load_oxigraph_store(integrated: Graph) -> None:
    """rdf/integrated.nt を永続 Oxigraph ストアへ一括ロードする(SPARQL実行を高速化するため)。"""
    import shutil

    from rdflib.graph import DATASET_DEFAULT_GRAPH_ID

    store_path = RDF_DIR / "oxigraph_store"
    if store_path.exists():
        shutil.rmtree(store_path)
    ox = Graph(store="Oxigraph", identifier=DATASET_DEFAULT_GRAPH_ID)
    ox.open(str(store_path), create=True)
    ox.parse(str(RDF_DIR / "integrated.nt"), format="nt")
    ox.close()


if __name__ == "__main__":
    main()

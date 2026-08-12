"""Knowledge Agent (仕様書 §4 Agent A, §6, §7)。

自然言語 -> Entity抽出 -> MONDO検索 -> RDF(SPARQL)で関連Phenotype/Geneを取得、という
決定的パイプライン。LLMには医学知識を保存させず、事実は常にRDFから取得する。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.agents.query_parser import extract_entity_phrase, is_followup_query
from app.graph.rdf_to_networkx import node_info
from app.graph.subgraph import get_subgraph, subgraph_to_dict
from app.tools import llm_client
from app.tools.hgnc import hgnc_search
from app.tools.hpo import hpo_search
from app.tools.mondo import mondo_search
from app.tools.sparql import sparql_query

ACCEPT_SCORE_THRESHOLD = 85.0


@dataclass
class KnowledgeResult:
    status: str  # "ok" | "ambiguous" | "not_found"
    query: str
    disease: dict | None = None
    candidates: list[dict] = field(default_factory=list)
    phenotypes: list[dict] = field(default_factory=list)
    genes: list[dict] = field(default_factory=list)
    subgraph: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "status": self.status,
            "query": self.query,
            "disease": self.disease,
            "candidates": self.candidates,
            "phenotypes": self.phenotypes,
            "genes": self.genes,
            "warnings": self.warnings,
        }


class KnowledgeAgent:
    """MONDO / HPO / HGNC / RDF を探索する Agent A。"""

    def run(self, query: str, context: dict | None = None) -> KnowledgeResult:
        context = context or {}

        if is_followup_query(query) and context.get("disease"):
            disease = context["disease"]
        else:
            phrase = extract_entity_phrase(query)
            candidates = mondo_search(phrase, limit=5)
            best = candidates[0] if candidates else None

            # ルールベース抽出で見つからない/確信度が低い場合のみ、OpenAIでEntity名の
            # 候補を再抽出してMONDOに再検証する(OPENAI_API_KEY未設定なら何もしない)。
            # LLMの出力そのものは事実として扱わず、MONDO上の実在Entityにfuzzy matchした
            # 場合のみ採用する(§34: RDF -> Agent -> LLM の原則を維持)。
            if (not candidates or best["score"] < ACCEPT_SCORE_THRESHOLD) and llm_client.is_enabled():
                llm_phrase = llm_client.extract_entity_llm(query)
                if llm_phrase and llm_phrase != phrase:
                    llm_candidates = mondo_search(llm_phrase, limit=5)
                    llm_best = llm_candidates[0] if llm_candidates else None
                    if llm_best and (best is None or llm_best["score"] > best["score"]):
                        phrase, candidates, best = llm_phrase, llm_candidates, llm_best

            if not candidates:
                return KnowledgeResult(
                    status="not_found",
                    query=query,
                    warnings=[f"「{phrase}」に一致する疾患がMONDOに見つかりませんでした。"],
                )
            if best["score"] < ACCEPT_SCORE_THRESHOLD:
                return KnowledgeResult(
                    status="ambiguous",
                    query=query,
                    candidates=candidates,
                    warnings=[f"「{phrase}」に確信を持って一致する疾患が見つかりません。候補から選択してください。"],
                )
            disease = {"entity_type": "disease", "id": best["id"], "label": best["label"], "source": "MONDO"}

        return self._explore_disease(query, disease)

    def _explore_disease(self, query: str, disease: dict) -> KnowledgeResult:
        mondo_id = disease["id"]
        warnings: list[str] = []

        exists = sparql_query(
            f'ASK {{ obo:{mondo_id.replace(":", "_")} a medkg:Disease }}'
        )["rows"][0]["ask"]
        if not exists:
            warnings.append(f"{mondo_id} はRDF上に存在しません(内部エラー)。")

        G = get_subgraph(mondo_id, depth=2)
        sg = subgraph_to_dict(G)

        phenotypes = []
        genes = []
        # subgraph_to_dict の source/target はURI文字列。root disease起点のエッジのみ拾う。
        root_uri = None
        for n, d in G.nodes(data=True):
            if d.get("id") == mondo_id:
                root_uri = n
                break

        for edge in sg["edges"]:
            if edge["source"] != root_uri:
                continue
            target_info = G.nodes[edge["target"]]
            entry = {
                "id": target_info["id"],
                "label": target_info["label"],
                "relation": edge["relation"],
                "source": edge.get("data_source", ""),
                "evidence_type": edge.get("evidence_type", ""),
            }
            if edge["relation"] == "has_phenotype":
                phenotypes.append(entry)
            elif edge["relation"] == "associated_with":
                genes.append(entry)

        if not phenotypes:
            warnings.append("RDF上に登録された関連HPO(表現型)はありませんでした。")
        if not genes:
            warnings.append(
                "RDF(MONDO)上に直接の germline mutation 遺伝子関連は登録されていません"
                "(多因子疾患の場合、単一遺伝子による説明がないため正しい結果である可能性があります)。"
            )

        return KnowledgeResult(
            status="ok",
            query=query,
            disease=disease,
            phenotypes=phenotypes,
            genes=genes,
            subgraph=sg,
            warnings=warnings,
        )

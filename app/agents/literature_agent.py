"""Literature Agent (仕様書 §4 Agent B, §12, §13)。

現バージョンでは PubMed/PMC API 連携は未実装 (ユーザーの今回のスコープ決定により、
LightRAG統合を優先し PubMed 検索は次フェーズに先送り)。そのため本Agentは:

1. 検索クエリ文字列だけは仕様書 §12.2 の形式で生成する (`"Disease" AND "Gene"`)。
2. 実際の文献検索は行わず、literature_support=False / evidence_count=0 を返す。
3. 代わりにLightRAG-lite (RDF由来ドキュメントのローカル検索) から関連テキストを提示するが、
   これは「文献エビデンス」ではなく「オントロジー由来の説明文」であることを明示する。

Critic Agent はこの区別を用いて、Evidence Level を E3 以上に引き上げない。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.agents.knowledge_agent import KnowledgeResult
from app.tools.lightrag_tool import ensure_document, search_documents


@dataclass
class LiteratureResult:
    search_queries: list[str] = field(default_factory=list)
    pubmed_available: bool = False
    evidence_count: int = 0
    ontology_text_snippets: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {
            "search_queries": self.search_queries,
            "pubmed_available": self.pubmed_available,
            "evidence_count": self.evidence_count,
            "ontology_text_snippets": self.ontology_text_snippets,
            "warnings": self.warnings,
        }


class LiteratureAgent:
    def run(self, k_result: KnowledgeResult) -> LiteratureResult:
        if k_result.status != "ok" or not k_result.disease:
            return LiteratureResult(warnings=["Knowledge Agentの結果が不十分なため文献検索をスキップしました。"])

        disease_label = k_result.disease["label"]
        queries = []
        for gene in k_result.genes:
            queries.append(f'"{disease_label}" AND "{gene["label"]}"')
        if not k_result.genes:
            queries.append(f'"{disease_label}"')

        ensure_document(k_result.disease["id"])
        snippets = search_documents(disease_label, top_k=3)

        return LiteratureResult(
            search_queries=queries,
            pubmed_available=False,
            evidence_count=0,
            ontology_text_snippets=snippets,
            warnings=[
                "PubMed/PMC APIは本バージョンでは未統合のため、文献による検証(E3以上)は実施していません。",
                "上記 search_queries は、統合時にそのままPubMed検索へ渡せるクエリ例です。",
            ],
        )

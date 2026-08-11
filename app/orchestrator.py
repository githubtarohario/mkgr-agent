"""Orchestrator (仕様書 §18-20, §32)。

3 Agent (Knowledge / Literature / Critic) を管理し、最終回答を仕様書§32形式で生成する。
"""
from __future__ import annotations

from app.agents.critic_agent import CriticAgent
from app.agents.knowledge_agent import KnowledgeAgent, KnowledgeResult
from app.agents.literature_agent import LiteratureAgent
from app.agents.query_parser import wants_definition, wants_evidence, wants_graph
from app.graph.subgraph import get_subgraph
from app.graph.graphml_export import export_graphml

MAX_ITERATIONS = 3


class Orchestrator:
    def __init__(self) -> None:
        self.knowledge_agent = KnowledgeAgent()
        self.literature_agent = LiteratureAgent()
        self.critic_agent = CriticAgent()
        self.session_context: dict = {}

    def run(self, query: str) -> dict:
        iteration = 0
        k_result: KnowledgeResult | None = None
        while iteration < MAX_ITERATIONS:
            iteration += 1
            k_result = self.knowledge_agent.run(query, self.session_context)
            if k_result.status == "ok":
                break
            # status が ambiguous / not_found の場合、ルールベースMVPでは再質問が必要なため
            # ここでループを打ち切りユーザーへ選択肢を返す(§20 の再探索はLLMプランナー導入後に強化)。
            break

        assert k_result is not None

        if k_result.status != "ok":
            return self._format_clarification(k_result)

        self.session_context["disease"] = k_result.disease

        l_result = self.literature_agent.run(k_result)
        c_result = self.critic_agent.run(k_result, l_result)

        graph_path = None
        if wants_graph(query):
            G = get_subgraph(k_result.disease["id"], depth=2)
            graph_path = export_graphml(G, k_result.disease["id"])

        report_text = self._format_report(
            query, k_result, l_result, c_result,
            include_evidence=wants_evidence(query) or True,
            include_definition=wants_definition(query),
            graph_path=graph_path,
        )

        return {
            "status": "completed",
            "iterations": iteration,
            "disease": k_result.disease,
            "phenotypes": k_result.phenotypes,
            "genes": k_result.genes,
            "evidence": c_result["verdicts"],
            "graph": graph_path,
            "answer": report_text,
        }

    def _format_clarification(self, k_result: KnowledgeResult) -> dict:
        lines = [f"「{k_result.query}」について確認できませんでした。", ""]
        for w in k_result.warnings:
            lines.append(f"- {w}")
        if k_result.candidates:
            lines.append("")
            lines.append("候補:")
            for c in k_result.candidates:
                lines.append(f"・{c['label']} ({c['id']}) score={c['score']}")
        return {
            "status": k_result.status,
            "disease": None,
            "phenotypes": [],
            "genes": [],
            "evidence": [],
            "graph": None,
            "answer": "\n".join(lines),
        }

    def _format_report(
        self,
        query: str,
        k: KnowledgeResult,
        lit: LiteratureResult,
        crit: dict,
        include_evidence: bool,
        include_definition: bool,
        graph_path: str | None,
    ) -> str:
        d = k.disease
        lines = ["疾患", d["label"], d["id"], ""]

        if include_definition:
            from app.tools.lightrag_tool import ensure_document

            ensure_document(d["id"])

        lines.append("関連HPO")
        if k.phenotypes:
            for p in k.phenotypes:
                lines.append(f"・{p['label']} ({p['id']})")
        else:
            lines.append("・(RDF上に登録なし)")
        lines.append("")

        lines.append("関連遺伝子")
        if k.genes:
            for g in k.genes:
                lines.append(f"・{g['label']} ({g['id']})")
        else:
            lines.append("・(RDF上に直接のgermline mutation関連なし)")
        lines.append("")

        if include_evidence:
            lines.append("Evidence")
            for v in crit["verdicts"]:
                lines.append(f"{v['claim']}")
                lines.append(f"  ├── Evidence Level: {v['evidence_level']} ({_level_meaning(v['evidence_level'])})")
                lines.append(f"  ├── RDF: {'関連あり' if v['verified'] else '確認できず'}")
                lines.append(f"  ├── 文献(PubMed): 未実施")
                lines.append(f"  └── Confidence: {v['confidence']}")
            lines.append("")

            if lit.search_queries:
                lines.append("文献検索クエリ (未実行・参考):")
                for q in lit.search_queries[:5]:
                    lines.append(f"・{q}")
                lines.append("")

        if graph_path:
            lines.append(f"グラフ出力: {graph_path}")
            lines.append("")

        lines.append("注意")
        for w in crit["overall_warnings"]:
            lines.append(w)

        return "\n".join(lines)


def _level_meaning(level: str) -> str:
    from app.models.evidence import EVIDENCE_LEVEL_MEANING

    return EVIDENCE_LEVEL_MEANING.get(level, "")

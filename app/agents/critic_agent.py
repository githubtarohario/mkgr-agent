"""Critic Agent (仕様書 §4 Agent C, §16, §17)。

Knowledge Agent / Literature Agent の結果を検証し、Evidence Levelと警告を付与する。
このAgent自身は新しい医学的事実を生成しない。RDFに存在するか(ASK)を再確認するだけ。
"""
from __future__ import annotations

from app.agents.knowledge_agent import KnowledgeResult
from app.agents.literature_agent import LiteratureResult
from app.graph.ns import hgnc_uri, hp_uri, mondo_uri
from app.models.evidence import CriticVerdict
from app.tools.sparql import sparql_query

_PREDICATE_URI = {
    "has_phenotype": "medkg:has_phenotype",
    "associated_with": "medkg:associated_with",
}

_RELATION_WARNINGS = {
    "has_phenotype": (
        "HPO臨床アノテーションであり、対象疾患の全患者に必発する表現型とは限りません"
        "(頻度は個別に確認してください)。"
    ),
    "associated_with": (
        "MONDOに登録された germline mutation による関連であり、「関連」は治療標的としての"
        "有効性や臨床的意義を保証するものではありません(§17)。"
    ),
}


def _target_uri(entity_id: str):
    prefix = entity_id.split(":")[0].upper()
    if prefix == "HP":
        return hp_uri(entity_id)
    if prefix == "HGNC":
        return hgnc_uri(entity_id)
    raise ValueError(f"Unsupported entity id: {entity_id}")


class CriticAgent:
    def run(self, k_result: KnowledgeResult, l_result: LiteratureResult) -> dict:
        if k_result.status != "ok" or not k_result.disease:
            return {
                "verdicts": [],
                "sufficient": False,
                "overall_warnings": list(k_result.warnings),
            }

        disease = k_result.disease
        verdicts: list[CriticVerdict] = []

        for entry in k_result.phenotypes:
            verdicts.append(self._verify(disease, "has_phenotype", entry, l_result))
        for entry in k_result.genes:
            verdicts.append(self._verify(disease, "associated_with", entry, l_result))

        overall_warnings = list(k_result.warnings)
        if not l_result.pubmed_available:
            overall_warnings.append(
                "PubMed/PMCによる文献検証は本バージョンでは未実施です。Evidence LevelはE2(RDF/ontology)止まりです。"
            )
        overall_warnings.append(
            "本システムはResearch Supportであり、Clinical Decision Systemではありません(§33)。"
        )

        return {
            "verdicts": [v.model_dump() for v in verdicts],
            "sufficient": True,
            "overall_warnings": overall_warnings,
        }

    def _verify(self, disease: dict, predicate: str, target: dict, l_result: LiteratureResult) -> CriticVerdict:
        subj = mondo_uri(disease["id"])
        obj = _target_uri(target["id"])
        pred_uri = _PREDICATE_URI[predicate]

        ask = sparql_query(f"ASK {{ <{subj}> {pred_uri} <{obj}> }}")
        exists = bool(ask["rows"][0]["ask"])

        warnings = [_RELATION_WARNINGS[predicate], "文献(PubMed)による検証は未実施です。"]
        if not exists:
            warnings.insert(0, "RDF上に当該関係が確認できませんでした(内部エラーの可能性)。")

        evidence_level = "E2" if exists else "E0"
        confidence = 0.6 if exists else 0.0

        return CriticVerdict(
            claim=f"{disease['label']} --{predicate}--> {target['label']}",
            verified=exists,
            confidence=confidence,
            evidence_level=evidence_level,
            knowledge_source=f"RDF/{target.get('source', 'unknown')}",
            literature_support=False,
            evidence_count=0,
            warnings=warnings,
        )

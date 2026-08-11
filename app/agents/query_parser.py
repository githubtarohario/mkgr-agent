"""自然言語クエリからEntityフレーズを抽出する簡易ヒューリスティック。

仕様書 §6 Step1 (Entity抽出) はLLMの自然言語理解を前提とするが、本MVPはLLM API呼び出し
なしのルールベースで組む方針のため、日本語の助詞・定型句で区切る素朴な抽出器で代替する。
将来、LLMベースのNERに置き換えることを想定している。
"""
from __future__ import annotations

import re

# クエリ末尾の定型句(疾患名の直後に現れやすいもの)。マッチした位置より前を候補フレーズとする。
_STOP_PATTERNS = [
    r"に関連する.*",
    r"に対する.*",
    r"についての?.*",
    r"とは(何ですか|なんですか|何か)?.*",
    r"を(調べ|挙げ|探|検索|教え|作成|作って|生成|描い|可視化).*",
    r"の(HPO|表現型|遺伝子|タンパク質|薬|治療薬|グラフ|graph|GraphML|根拠|エビデンス).*",
    r"の.*",
]

_FOLLOWUP_MARKERS = ("その", "この", "それ", "これ")


def extract_entity_phrase(query: str) -> str:
    q = query.strip().strip("。?？")
    cut_positions = []
    for pat in _STOP_PATTERNS:
        m = re.search(pat, q)
        if m and m.start() > 0:
            cut_positions.append(m.start())
    if cut_positions:
        return q[: min(cut_positions)].strip()
    return q


def is_followup_query(query: str) -> bool:
    return any(marker in query for marker in _FOLLOWUP_MARKERS)


def wants_graph(query: str) -> bool:
    return any(k in query for k in ("グラフ", "graphml", "graph", "可視化", "Gephi", "gephi"))


def wants_evidence(query: str) -> bool:
    return any(k in query for k in ("根拠", "エビデンス", "evidence", "証拠"))


def wants_definition(query: str) -> bool:
    return any(k in query for k in ("とは", "何か", "何ですか", "説明して", "教えて"))

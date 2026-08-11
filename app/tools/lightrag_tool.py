"""LightRAG-lite (仕様書 §14, §15 の代替実装)。

本物の LightRAG ライブラリは文書からのEntity/Relation抽出やクエリ応答生成に外部LLM
(および埋め込みAPI)を必須とする。今回のスコープ決定(ルールベースMVP、APIキー未設定)に
合わせ、依存を最小化した「ドキュメント生成 + ローカルTF-IDF検索」で代替する。

重要: これはRDFの複製ではない。RDFから導出した自然言語ドキュメント(§15形式)を
検索対象にするだけで、医学的事実の正本はあくまでRDFのままである(§2の原則)。
本物のLightRAG/埋め込みAPIキーが用意でき次第、この検索部分だけ差し替えられるように
`search_documents` のインターフェースは変えない設計にしている。
"""
from __future__ import annotations

from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.graph.subgraph import get_subgraph

DOCS_DIR = Path(__file__).resolve().parents[2] / "lightrag" / "documents"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


def _doc_path(mondo_id: str) -> Path:
    return DOCS_DIR / f"{mondo_id.replace(':', '_')}.txt"


def build_document_for_disease(mondo_id: str) -> str:
    """仕様書 §15 のDocument形式でRDFから文章化する。"""
    G = get_subgraph(mondo_id, depth=1)
    root_uri = None
    for n, d in G.nodes(data=True):
        if d.get("id") == mondo_id:
            root_uri = n
            break
    if root_uri is None:
        return f"Disease ID: {mondo_id}\n\n(RDF上にEntityが見つかりません)\n"

    label = G.nodes[root_uri]["label"]
    lines = [f"Disease ID: {mondo_id}", "", "Disease:", label, ""]

    phenotypes = []
    genes = []
    for u, v, d in G.edges(data=True):
        if u != root_uri:
            continue
        target = G.nodes[v]
        if d["relation"] == "has_phenotype":
            phenotypes.append(target)
        elif d["relation"] == "associated_with":
            genes.append(target)

    if phenotypes:
        lines.append("Associated phenotype:")
        for p in phenotypes:
            lines.append(f"{p['id']} ({p['label']})")
        lines.append("")

    if genes:
        lines.append("Associated gene:")
        for gnode in genes:
            lines.append(f"{gnode['id']} ({gnode['label']})")
        lines.append("")

    lines.append("Relations:")
    for u, v, d in G.edges(data=True):
        if u != root_uri:
            continue
        lines.append(f"{G.nodes[u]['id']}\n{d['relation']}\n{G.nodes[v]['id']}\n")

    return "\n".join(lines)


def ensure_document(mondo_id: str) -> str:
    """ドキュメントが未生成ならRDFから生成しキャッシュする。既存なら再利用する。"""
    path = _doc_path(mondo_id)
    if not path.exists():
        text = build_document_for_disease(mondo_id)
        path.write_text(text, encoding="utf-8")
        return text
    return path.read_text(encoding="utf-8")


def search_documents(query: str, top_k: int = 3) -> list[dict]:
    """lightrag/documents/ 配下のRDF由来ドキュメントをTF-IDFでローカル検索する。

    PubMed文献ではなく「オントロジー由来テキスト」の検索であることに注意。
    """
    files = sorted(DOCS_DIR.glob("*.txt"))
    if not files:
        return []

    texts = [f.read_text(encoding="utf-8") for f in files]
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        matrix = vectorizer.fit_transform(texts + [query])
    except ValueError:
        return []
    sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()

    ranked = sorted(zip(files, texts, sims), key=lambda x: -x[2])[:top_k]
    results = []
    for f, text, score in ranked:
        if score <= 0:
            continue
        results.append(
            {
                "doc_id": f.stem.replace("_", ":", 1),
                "score": round(float(score), 3),
                "snippet": text[:400],
                "source_type": "ontology_derived_text",
            }
        )
    return results

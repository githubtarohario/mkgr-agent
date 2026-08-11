"""MVP成功条件 (仕様書 §37 Test1-3,5,6) のスモークテスト。Test4はPubMed未実装のためスキップ。"""
from app.orchestrator import Orchestrator
from app.tools.hgnc import hgnc_search
from app.tools.hpo import hpo_search
from app.tools.mondo import mondo_search
from app.tools.sparql import sparql_query


def test_mondo_search_finds_t1d():
    results = mondo_search("1型糖尿病")
    assert results[0]["id"] == "MONDO:0005147"


def test_hpo_search_finds_polyuria():
    results = hpo_search("polyuria")
    assert results[0]["id"] == "HP:0000103"


def test_hgnc_search_finds_cftr():
    results = hgnc_search("CFTR")
    assert results[0]["id"] == "HGNC:1884"


def test_sparql_ask_true_for_known_relation():
    result = sparql_query(
        "ASK { obo:MONDO_0009061 medkg:associated_with hgnc:1884 }"
    )
    assert result["rows"][0]["ask"] is True


def test_t1d_has_phenotypes_and_no_hallucinated_gene():
    orch = Orchestrator()
    result = orch.run("1型糖尿病に関連する表現型と遺伝子を調べて")
    assert result["status"] == "completed"
    assert result["disease"]["id"] == "MONDO:0005147"
    assert len(result["phenotypes"]) > 0
    # 多因子疾患であり、MONDOにgermline mutation根拠がないため遺伝子は空であるべき(ハルシネーション防止の確認)
    assert result["genes"] == []


def test_cystic_fibrosis_gene_cftr():
    orch = Orchestrator()
    result = orch.run("嚢胞性線維症に関連する遺伝子を調べて")
    gene_ids = [g["id"] for g in result["genes"]]
    assert "HGNC:1884" in gene_ids


def test_evidence_has_level_and_no_literature_overclaim():
    orch = Orchestrator()
    result = orch.run("嚢胞性線維症の根拠を示して")
    assert result["evidence"], "evidence should not be empty"
    for v in result["evidence"]:
        assert v["evidence_level"] == "E2"
        assert v["literature_support"] is False


def test_graph_export():
    orch = Orchestrator()
    result = orch.run("嚢胞性線維症のグラフを作って")
    assert result["graph"] is not None


def test_unknown_disease_does_not_hallucinate():
    orch = Orchestrator()
    result = orch.run("Xyzzyplexovirus症候群について教えて")
    assert result["status"] in ("not_found", "ambiguous")
    assert result["disease"] is None

# MKGR-Agent (Medical Knowledge Graph Research Agent) — MVP

`CLAUDE.md` の詳細仕様書に基づく、医学知識グラフ型 3-Agent Research System の MVP (Phase 1) 実装。

**Disease → Phenotype → Gene** のループ (仕様書 §41) が動く最小構成:

```
MONDO + HPO + HGNC (data/)
  → RDF (rdf/*.ttl, rdf/integrated.nt, Oxigraphストア rdf/oxigraph_store)
  → SPARQL Tool
  → Knowledge Agent (ルールベースEntity抽出 + RDF探索)
  → Literature Agent (PubMed未統合。LightRAG-liteでRDF由来テキストのみ検索)
  → Critic Agent (RDF上の関係を再検証し Evidence Level を付与)
  → 最終回答 (§32形式) + GraphML (Gephi用)
```

## セットアップ

### venv を使う場合

```
py -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m app.main --build-rdf   # 初回のみ。数分かかる。
```

### conda を使う場合

```
conda create -n mkgr-agent python=3.11 -y
conda activate mkgr-agent
pip install -r requirements.txt
python -m app.main --build-rdf   # 初回のみ。数分かかる。
```

環境を削除する場合は `conda deactivate && conda env remove -n mkgr-agent`。

## 使い方

venv の場合は `.venv/Scripts/python`、conda の場合は `conda activate mkgr-agent` 後の `python` に読み替える。

```
python -m app.main "1型糖尿病に関連する表現型と遺伝子を調べて"
python -m app.main "嚢胞性線維症のグラフを作って"
python -m app.main --json "1型糖尿病とは何か"
```

## OpenAI連携 (任意)

既定はルールベース(`app/agents/query_parser.py` の正規表現 + `app/tools/ja_alias.py` の
日本語疾患名辞書 + fuzzy match)のみで動作し、OpenAIは**設定しなくても動く**。

環境変数 `OPENAI_API_KEY` を設定すると、ルールベース抽出が失敗/確信度が低い場合に限り
`app/tools/llm_client.py` がOpenAI(既定モデル `gpt-4o-mini`。`MKGR_LLM_MODEL` で変更可)に
Entity名の抽出をフォールバックする。

```
# venv の場合
$env:OPENAI_API_KEY = "sk-..."          # PowerShell
export OPENAI_API_KEY="sk-..."           # bash

# 使うモデルを変えたい場合(任意)
$env:MKGR_LLM_MODEL = "gpt-4o-mini"
```

**LLMは疾患名候補の文字列を抽出するだけ**で、抽出結果は必ず `mondo_search()` で
MONDO本体に対してfuzzy再検証される(`ACCEPT_SCORE_THRESHOLD=85`未満は不採用)。
LLMが医学的事実そのものを生成・保存することはない(仕様書 §34 の
「RDF → Agent → LLM」の原則を維持)。`OPENAI_API_KEY` 未設定時は常にルールベースのみで
動作し、挙動は変わらない。

## 今回のスコープと既知の制約

ユーザーとの合意に基づき、以下を意図的に MVP の範囲外としている。

- **LLMによるEntity抽出は既定では未使用。** 上記「OpenAI連携」参照。`OPENAI_API_KEY` 未設定時は
  `app/agents/query_parser.py` の簡易パターンマッチと `app/tools/ja_alias.py` の日本語疾患名辞書
  (約30語)のみで代替する。辞書にない日本語疾患名や複雑な言い回しは正しく抽出できない場合がある。
- **PubMed/PMC検索は未実装。** `Literature Agent` は検索クエリ文字列の生成のみ行い、
  実際の文献取得は行わない。そのため Evidence Level は **E2 (RDF/ontology) が上限**。
- **LightRAGは本物のライブラリではなく「LightRAG-lite」。** RDFから生成したドキュメント
  (`lightrag/documents/`) に対するローカルTF-IDF検索であり、外部LLM/埋め込みAPIを必要としない。
  文献ではなく "ontology_derived_text" である点に注意。
- **Disease-Gene関係はMONDOの `has_material_basis_in_germline_mutation_in` のみ採用。**
  HGNCの`omim_id`(遺伝子側のOMIM番号)とMONDOのxref OMIM(疾患側のOMIM番号)は別の名前空間の
  ため、意図的にブリッジしていない(誤った関係の生成を防ぐため)。そのため多因子疾患
  (1型糖尿病、多発性硬化症など)は遺伝子欄が空になるのが正しい挙動。
- **phenotype.hpoaは「希少疾患」のHPOアノテーションのみを含む**(OMIM/ORPHANET/DECIPHER収載分)。
  一般的な疾患(多発性硬化症など)はHPO関連が0件になる場合があるが、これはデータソース側の
  カバレッジの限界であり、本システムの不具合ではない。
- **ChEBI / DrugBank / UniProt は未統合。** `data/` に配置済みだが、Phase 2以降で追加する
  (仕様書 §40 の開発優先順位に準拠)。DrugBank CSVは簡易版で行崩れがあり、そのままでは
  信頼できないため要修正。

## ディレクトリ構成

`app/agents/` `app/tools/` `app/graph/` `app/models/` は仕様書 §24 に準拠。
`app/graph/build_rdf.py` が唯一 RDF に書き込むスクリプトで、実行時 (`app/graph/store.py`) は
read-only。

## テスト

```
.venv/Scripts/python -m pytest tests/
```

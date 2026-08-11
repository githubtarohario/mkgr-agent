# 医学知識グラフ型 3-Agent Research System

**詳細仕様書 Version 1.0**

---

## 1. システム概要

### 1.1 システム名称

**Medical Knowledge Graph Research Agent**

略称: **MKGR-Agent**

### 1.2 目的

MONDO、HPO、HGNC、UniProt、ChEBI、DrugBank 等の医学・生命科学データを RDF 形式で統合し、
3 つの AI Agent を利用して、以下を行う。

- 疾患検索
- 表現型検索
- 遺伝子検索
- タンパク質検索
- 化合物検索
- 医薬品検索
- 文献検索
- 疾患－遺伝子－薬剤ネットワーク探索
- Drug Repurposing 候補探索
- エビデンス確認

**本システムでは Neo4j を使用しない。**
そしてハルシネーションをなくすことを目標とする
---

## 2. 基本設計思想

本システムでは、以下の 4 つを明確に分離する。

コンポーネント  役割 
RDF  医学知識の正規データ 
SPARQL  正確な構造化検索 
LightRAG  自然言語・文書検索 
Agent  調査手順の計画・実行・検証 
NetworkX  グラフ解析 
Gephi  グラフ可視化 
LLM  意味理解・計画・説明生成 

とする。

**重要な設計原則**
LLM を医学知識そのものの保存場所にしない
ことである。医学的な ID や関係は RDF を正本とする。

## 3. 全体アーキテクチャ

```mermaid
flowchart TD
    User --> Orchestrator["Orchestrator Controller"]

    Orchestrator --> KA["Knowledge Agent"]
    Orchestrator --> LA["Literature Agent"]
    Orchestrator --> CA["Critic Agent"]

    KA --> RDF["RDF Knowledge Graph"]
    LA --> LIT["PubMed / PMC / Literature"]

    RDF --> MONDO[MONDO]
    RDF --> HPO[HPO]
    RDF --> HGNC[HGNC]
    RDF --> UniProt[UniProt]
    RDF --> ChEBI[ChEBI]
    RDF --> DrugBank[DrugBank]

    MONDO & HPO & HGNC & UniProt & ChEBI & DrugBank --> LightRAG
    LIT --> LightRAG
    CA -.検証.-> LightRAG

    LightRAG --> FinalAnswer["Final Answer"]
```

---

## 4. 3 Agent の責務

### Agent A：Knowledge Agent

**目的**
医学オントロジー・知識グラフを正確に探索する。

**担当**
- MONDO
- HPO
- HGNC
- UniProt
- ChEBI
- DrugBank
- RDF
- SPARQL

**主な処理**

```
自然言語
  ↓
疾患・遺伝子・薬剤等の Entity 認識
  ↓
正式 ID への変換
  ↓
RDF 検索
  ↓
関連 Entity 取得
  ↓
サブグラフ生成
```

### Agent B：Literature Agent

**目的**
論文・文献から医学的エビデンスを探索する。

**担当**
- PubMed
- PMC
- Cross-reference 情報
- LightRAG

**主な処理**

```
Knowledge Agent の検索結果
  ↓
検索キーワード生成
  ↓
PubMed / PMC 検索
  ↓
論文取得
  ↓
LightRAG 検索
  ↓
Evidence 候補
```

### Agent C：Critic Agent

**目的**
Knowledge Agent と Literature Agent の結果を検証する。

**主な検証項目**
1. Entity ID が正しいか
2. Entity 間の関係が RDF に存在するか
3. 論文が主張を支持しているか
4. 「関連」と「因果」を混同していないか
5. Drug indication と単なる研究対象を混同していないか
6. 推論結果とデータベース上の事実を区別しているか
7. 根拠が不足していないか

---

## 5. Agent 間通信

Agent 間では自然言語だけで情報を渡さない。基本的には JSON 形式の構造化データを使用する。

**Disease の例:**
```json
{
  "entity_type": "disease",
  "id": "MONDO:xxxxxxx",
  "label": "type 1 diabetes mellitus",
  "source": "MONDO"
}
```

**Gene の場合:**
```json
{
  "entity_type": "gene",
  "id": "HGNC:xxxx",
  "symbol": "GENE1",
  "source": "HGNC"
}
```

**Drug の場合:**
```json
{
  "entity_type": "drug",
  "id": "DBxxxxx",
  "label": "Example Drug",
  "source": "DrugBank"
}
```

---

## 6. Knowledge Agent 詳細仕様

### 6.1 入力

自然言語。

例：`1型糖尿病に関連する遺伝子を調べてください。`

### 6.2 処理

**Step 1** — Entity を抽出する。
`1型糖尿病`

**Step 2** — MONDO Entity を検索。
`MONDO:xxxxxxx`

**Step 3** — RDF から関連関係を取得。
```
Disease
  ├── phenotype → HPO
  ├── gene → HGNC
  └── ...
```

**Step 4** — 必要に応じて Gene を UniProt にリンク。
```
HGNC
  ↓
UniProt
  ↓
Protein
```

**Step 5** — Chemical / Drug まで探索する。
```
Protein
  ↓
Chemical
  ↓
Drug
```

---

## 7. Knowledge Agent Tool 仕様

Knowledge Agent には以下の Tool を提供する。

- `mondo_search()`
- `hpo_search()`
- `hgnc_search()`
- `uniprot_search()`
- `chebi_search()`
- `drugbank_search()`
- `sparql_query()`
- `get_subgraph()`

### 7.1 mondo_search

```python
mondo_search(
    query: str
) -> list[Entity]
```

返却：
```json
[
  {
    "id": "MONDO:xxxx",
    "label": "Type 1 diabetes mellitus"
  }
]
```

### 7.2 hpo_search

```python
hpo_search(
    query: str
) -> list[Entity]
```

### 7.3 hgnc_search

```python
hgnc_search(
    query: str
) -> list[Entity]
```

### 7.4 SPARQL Tool

```python
sparql_query(
    query: str
) -> QueryResult
```

この Tool は重要。LLM が勝手に医学的事実を生成するのではなく、

```
LLM
  ↓
SPARQL 生成
  ↓
RDF
  ↓
結果
```

とする。

---

## 8. RDF Knowledge Graph 仕様

### 8.1 正本

RDF を医学知識の正本とする。

保存形式：
- Turtle (`.ttl`)
- または、N-Triples (`.nt`)

---

## 9. RDF Entity モデル

基本 Entity：
- Disease
- Phenotype
- Gene
- Protein
- Chemical
- Drug
- Publication

---

## 10. RDF Relation モデル

基本関係：

```
Disease
  ├── has_phenotype   → Phenotype
  ├── associated_with → Gene
  └── treated_by      → Drug

Gene
  └── encodes → Protein

Protein
  ├── interacts_with → Protein
  ├── binds          → Chemical
  └── targeted_by    → Drug

Chemical
  └── component_of → Drug

Publication
  ├── supports → Disease
  ├── supports → Gene
  └── supports → Drug
```

実際の IRI・predicate は各データソースの公式定義を優先する。

---

## 11. Provenance 仕様

医学データでは「どこから得た情報なのか」を必ず保存する。

各 Relation に、
- `source`
- `source_id`
- `retrieved_at`
- `evidence_type`

を付与する。

例：
```json
{
  "subject": "MONDO:xxxx",
  "predicate": "associated_with",
  "object": "HGNC:xxxx",
  "source": "MONDO",
  "source_id": "MONDO:xxxx",
  "evidence_type": "ontology"
}
```

---

## 12. Literature Agent 仕様

### 12.1 入力

Knowledge Agent の結果。

例：
```json
{
  "disease": "MONDO:xxxx",
  "genes": [
    "HGNC:xxxx",
    "HGNC:yyyy"
  ],
  "drugs": [
    "DBxxxxx"
  ]
}
```

### 12.2 検索 Query 生成

Agent が、`"Type 1 diabetes" AND "GENE1"` や `"GENE1" AND "Drug A"` などの検索 Query を生成する。

---

## 13. Literature Agent の役割

Literature Agent は「医学的事実を確定する」のではない。

役割は、

> その主張を支持する文献が存在するか調べる

ことである。

例えば、`Drug A → Type 1 diabetes` という関係がある場合、`Drug A AND Type 1 diabetes` を検索する。

---

## 14. LightRAG の役割

LightRAG は主に、
- 論文本文
- 文献要約
- 大量の医学文章
- 疾患説明
- 研究背景
- 複数文献間の関連探索

を担当する。**RDF の代わりにしない。**

---

## 15. LightRAG に渡す Document 形式

例：

```
Disease ID: MONDO:xxxx

Disease:
Type 1 diabetes mellitus

Associated phenotype:
HP:xxxx

Associated gene:
HGNC:xxxx

Associated protein:
UniProt:xxxx

Associated chemical:
CHEBI:xxxx

Associated drug:
DBxxxxx
```

さらに関係を、

```
MONDO:xxxx
has_phenotype
HP:xxxx

MONDO:xxxx
associated_with
HGNC:xxxx

HGNC:xxxx
encodes
UniProt:xxxx
```

として文章化する。

---

## 16. Critic Agent 仕様

Critic Agent は最終回答を直接生成する Agent ではない。

**入力：** Knowledge Agent result + Literature Agent result

**出力：**
```json
{
  "claim": "Drug A is associated with Disease B",
  "verified": true,
  "confidence": 0.82,
  "knowledge_source": "RDF",
  "literature_support": true,
  "evidence_count": 5,
  "warnings": []
}
```

---

## 17. Evidence Level

最初のバージョンでは簡単な 5 段階にする。

| Level | 意味 |
|---|---|
| E0 | 根拠なし |
| E1 | LLM 推測のみ |
| E2 | RDF/ontology に関係あり |
| E3 | 文献による支持あり |
| E4 | 複数文献による支持 |
| E5 | 臨床的・公的データによる強い支持 |

重要なのは、**「RDF に関係がある」＝「医学的に有効」ではない**こと。

例えば、`Drug A └── related_to └── Disease B` が存在しても、「Drug A が Disease B を治療する」とは限らない。

---

## 18. Orchestrator 仕様

Orchestrator は 3 Agent を管理する。

**基本処理：**

```
User Query
  ↓
Query Analysis
  ↓
Planning
  ↓
Knowledge Agent
  ↓
Literature Agent
  ↓
Critic Agent
  ↓
Need more information?
  ↓
YES ──→ 再探索
  │
  NO
  ↓
Final Answer
```

---

## 19. Planning

質問例：`1型糖尿病に対する Drug Repurposing 候補を探してください。`

Orchestrator は、

**PLAN**
1. Disease を MONDO で特定
2. 関連 Gene を取得
3. Gene→Protein を取得
4. Protein→Drug を探索
5. 既存 Drug を抽出
6. 文献検索
7. Evidence 評価
8. Critic による検証
9. Candidate ranking
10. 回答生成

を作る。

---

## 20. Agent Loop

Agent は 1 回で終了させない。

```python
while not verified:

    plan
    execute
    evaluate
    critique

    if sufficient:
        break

    if missing_information:
        search_again()
```

最大反復回数：`MAX_ITERATIONS = 3` を推奨。無限ループを防ぐ。

---

## 21. NetworkX 仕様

RDF から NetworkX グラフを生成する。

```
RDF
  ↓
rdflib
  ↓
NetworkX MultiDiGraph
```

**Node 属性：**
- id
- label
- type
- ontology
- source

**Edge 属性：**
- relation
- source
- evidence

---

## 22. Subgraph 生成

Agent から、

```python
get_subgraph(
    root="MONDO:xxxx",
    depth=3
)
```

を呼び出せるようにする。

例えば、`MONDO → Gene → Protein → Drug` だけを抽出する。

---

## 23. Gephi 出力

NetworkX から、`medical_subgraph.graphml` を生成する。

Gephi では、
- Disease
- Phenotype
- Gene
- Protein
- Chemical
- Drug
- Publication

をノードタイプとして分類する。

---

## 24. 推奨プロジェクト構成

```
medical-agent/
│
├── app/
│   ├── main.py
│   ├── orchestrator.py
│   │
│   ├── agents/
│   │   ├── knowledge_agent.py
│   │   ├── literature_agent.py
│   │   └── critic_agent.py
│   │
│   ├── tools/
│   │   ├── mondo.py
│   │   ├── hpo.py
│   │   ├── hgnc.py
│   │   ├── uniprot.py
│   │   ├── chebi.py
│   │   ├── drugbank.py
│   │   ├── sparql.py
│   │   ├── pubmed.py
│   │   └── lightrag.py
│   │
│   ├── graph/
│   │   ├── rdf_loader.py
│   │   ├── rdf_to_networkx.py
│   │   └── subgraph.py
│   │
│   └── models/
│       ├── entity.py
│       ├── relation.py
│       └── evidence.py
│
├── data/
│   ├── mondo/
│   ├── hpo/
│   ├── hgnc/
│   ├── uniprot/
│   ├── chebi/
│   └── drugbank/
│
├── rdf/
│   ├── disease.ttl
│   ├── phenotype.ttl
│   ├── gene.ttl
│   ├── protein.ttl
│   ├── chemical.ttl
│   └── integrated.ttl
│
├── lightrag/
│   ├── documents/
│   └── working_dir/
│
├── output/
│   ├── graphml/
│   └── reports/
│
├── tests/
│
├── config.yaml
├── requirements.txt
└── README.md
```

---

## 25. 技術スタック

**初期版：**

```
Python
  ├── RDFLib
  ├── NetworkX
  ├── LightRAG
  ├── Pydantic
  ├── requests
  ├── SPARQL client
  └── LLM API
```

**可視化：** Gephi

**データ：** MONDO / HPO / HGNC / UniProt / ChEBI / DrugBank / PubMed / PMC

**Neo4j：** 使用しない

---

## 26. API 設計

将来的には REST API 化する。

**POST /research**

```json
{
  "query": "1型糖尿病の Drug Repurposing 候補を調べて"
}
```

**レスポンス：**
```json
{
  "status": "completed",
  "disease": [],
  "genes": [],
  "drugs": [],
  "evidence": [],
  "graph": "output/graphml/result.graphml",
  "answer": "..."
}
```

---

## 27. Agent の最初のユースケース（Phase 1）

最初から Drug Repurposing 全機能を作らない。

**Phase 1：**
```
疾患
  ↓
HPO
  ↓
Gene
```
を完成させる。

**質問：** 「1型糖尿病に関連する表現型と遺伝子を調べて」

---

## 28. Phase 2

```
Disease
  ↓
Gene
  ↓
Protein
```

**質問：** 「1型糖尿病に関連する遺伝子とタンパク質を調べて」

---

## 29. Phase 3

```
Disease
  ↓
Gene
  ↓
Protein
  ↓
Chemical
  ↓
Drug
```

**質問：** 「1型糖尿病に関連する既存薬とその標的を調べて」

---

## 30. Phase 4

Literature Agent を追加。

```
Disease
  ↓
Gene
  ↓
Drug
  ↓
PubMed
```

**質問：** 「この薬剤と1型糖尿病の関係を示す論文を調べて」

---

## 31. Phase 5

Critic Agent を追加。

```
Research
  ↓
Evidence
  ↓
Critic
  ↓
Verified Answer
```

ここで初めて、**「研究支援システム」**として使えるレベルを目指す。

---

## 32. 最終的な回答形式

ユーザーへの回答は、

```
疾患
1型糖尿病
MONDO:xxxx

関連HPO
・HPO:xxxx
・HPO:xxxx

関連遺伝子
・GENE1
・GENE2

関連タンパク質
・Protein A
・Protein B

候補薬剤
・Drug A
・Drug B

Evidence
Drug A
  ├── RDF: 関連あり
  ├── PubMed: 5件
  └── Confidence: 0.82

注意
これは Drug Repurposing 候補であり、
臨床的有効性を意味するものではありません。
```

という形式にする。

---

## 33. セキュリティ・安全設計

医学情報を扱うため、以下を原則とする。

**① Agent の推測と事実を区別**
FACT / INFERENCE / HYPOTHESIS を分離する。

**② 出典を保持**
すべての重要な主張について、`source` / `source_id` / `retrieved_at` を保存する。

**③ 臨床判断を自動化しない**
本システムは、**Research Support** であり、**Clinical Decision System** ではない。

---

## 34. 重要な設計原則

このプロジェクトでは、以下を絶対的な原則とする。

```mermaid
flowchart TD
    LLM --> 推論 --> Agent --> RDF --> OfficialIDs["Official IDs"]
    LLM --> 言語化 --> LightRAG
```

つまり、

- **LLM → RDF** ではなく、
- **RDF → Agent → LLM** を基本とする。

---

## 35. 最終目標

最終的には、ユーザーが、

> 「1型糖尿病について、特徴的な HPO を調べ、その HPO から関連遺伝子を探索し、関連タンパク質と既存薬まで追跡してください。さらに、その薬剤について最近の論文を調べ、Drug Repurposing 候補として評価してください。」

と入力すると、

```mermaid
flowchart TD
    User --> Orchestrator
    Orchestrator --> KA["Knowledge Agent"]
    Orchestrator --> LA["Literature Agent"]
    Orchestrator --> CA["Critic Agent"]
    KA --> RDF
    LA --> PubMed
    RDF --> LightRAG
    PubMed --> LightRAG
    CA -.検証.-> LightRAG
    LightRAG --> EvidenceCheck["Evidence Check"]
    EvidenceCheck --> FinalReport["Final Report"]
    FinalReport --> TextReport["Text Report"]
    FinalReport --> GraphML
    GraphML --> Gephi
```

まで自動的に実行する。これを本システムの**最終到達目標**とする。

---

## 36. MVP（最小実装）の範囲

最初の実装では、以下だけに限定する。

**データ**
- MONDO
- HPO
- HGNC

**Agent**
- Knowledge Agent
- Literature Agent
- Critic Agent

**機能**

```
疾患検索
  ↓
HPO検索
  ↓
Gene検索
  ↓
RDF生成
  ↓
SPARQL検索
  ↓
PubMed検索
  ↓
Critic検証
  ↓
LightRAG回答
```

**可視化**

```
RDF
  ↓
NetworkX
  ↓
GraphML
  ↓
Gephi
```

DrugBank、ChEBI、UniProt は **Phase 2 以降**に追加する。

---

## 37. MVP の成功条件

以下の質問に正しく回答できれば MVP 完成とする。

| # | テスト内容 |
|---|---|
| Test 1 | 「1型糖尿病とは何か？」 |
| Test 2 | 「1型糖尿病に関連する HPO を挙げて」 |
| Test 3 | 「1型糖尿病に関連する遺伝子を挙げて」 |
| Test 4 | 「その遺伝子について関連論文を探して」 |
| Test 5 | 「疾患→HPO→Gene のグラフを作って」 |
| Test 6 | 「回答の根拠を示して」 |

---

## 38. 将来拡張

MVP 完成後：

```
Phase 1: MONDO + HPO + HGNC
    ↓
Phase 2: + UniProt
    ↓
Phase 3: + ChEBI
    ↓
Phase 4: + DrugBank
    ↓
Phase 5: + PubMed/PMC
    ↓
Phase 6: + Clinical Trials
    ↓
Phase 7: + Drug Repurposing
    ↓
Phase 8: + 自律 Research Agent
```

最終的には、

> 「医学知識グラフを自律的に探索する Research Agent」

を目標とする。

---

## 39. システムの核心

このシステムで最も重要なのは、Agent を賢くすることではない。

重要なのは、

```
正確な Ontology
        +
正確な Knowledge Graph
        +
Literature Evidence
        +
Agent Planning
        +
Critic Verification
        +
LightRAG
```

を組み合わせることである。特に、

| データソース | 役割 |
|---|---|
| MONDO | Disease |
| HPO | Phenotype |
| HGNC | Gene |
| UniProt | Protein |
| ChEBI | Chemical |
| DrugBank | Drug |

という役割を明確にし、それぞれの公式 ID を RDF で保持する。

これによって、LLM の自然言語能力と、オントロジーの正確性を両立させる。

---

## 40. 開発優先順位

最初に作るべきものは次の順番とする。

1. RDF モデル
2. MONDO/HPO/HGNC データ取り込み
3. SPARQL 検索 Tool
4. Knowledge Agent
5. PubMed 検索 Tool
6. Literature Agent
7. Critic Agent
8. LightRAG 統合
9. NetworkX
10. Gephi 出力
11. UniProt
12. ChEBI
13. DrugBank
14. Drug Repurposing

この順番なら、途中でも動作するシステムを維持できる。

---

## 41. 推奨する最初の完成形

最初の目標は巨大な医学 KG を作ることではない。以下の小さなループを完成させる。

```mermaid
flowchart TD
    Q["「1型糖尿病」"] --> MONDO --> HPO --> HGNC --> PubMed --> Critic --> LightRAG --> A["「根拠付きの回答」"]
```

これが動いた後、

```
HGNC
  ↓
UniProt
  ↓
ChEBI
  ↓
DrugBank
```

を追加する。そうすれば最終的に、

```
Disease
  ↓
Phenotype
  ↓
Gene
  ↓
Protein
  ↓
Chemical
  ↓
Drug
  ↓
Literature
  ↓
Evidence
```

という**医学・創薬 Research Agent**へ自然に拡張できる。

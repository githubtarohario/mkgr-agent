"""OpenAI APIを使った自然言語Entity抽出(オプション機能)。

CLAUDE.md の設計原則(§34: LLM -> RDF ではなく RDF -> Agent -> LLM)を守るため、
このモジュールはクエリ文中のEntity名候補を「抽出」するだけで、医学的事実を一切
生成・保存しない。抽出結果は必ず呼び出し側で mondo_search() 等によりRDF/オントロジー
に対して再検証される(fuzzy matchで閾値未満なら不採用)。

環境変数 OPENAI_API_KEY が未設定、または呼び出しが失敗した場合は常に None を返し、
呼び出し側はルールベース抽出(app.agents.query_parser / app.tools.ja_alias)に
フォールバックする。すなわちOpenAIは完全にオプションであり、無くてもシステムは動作する。
"""
from __future__ import annotations

import os
from functools import lru_cache

DEFAULT_MODEL = "gpt-4o-mini"

SYSTEM_PROMPT = (
    "あなたは医学クエリから疾患名・遺伝子名・表現型名などのEntity名だけを抽出するアシスタントです。"
    "説明・関連情報・医学的事実を一切生成せず、クエリ中に書かれている固有名詞を1つだけ、"
    "できるだけ元の表記のまま出力してください。該当する固有名詞が無ければ NONE とだけ出力してください。"
)


def is_enabled() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


@lru_cache(maxsize=1)
def _get_client():
    from openai import OpenAI

    return OpenAI()


def extract_entity_llm(query: str) -> str | None:
    """LLMでクエリからEntity名候補を抽出する。未設定/失敗時はNoneを返す。"""
    if not is_enabled():
        return None

    model = os.environ.get("MKGR_LLM_MODEL", DEFAULT_MODEL)
    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            temperature=0,
            max_tokens=50,
        )
        text = (response.choices[0].message.content or "").strip()
    except Exception:
        return None

    if not text or text.upper() == "NONE":
        return None
    return text

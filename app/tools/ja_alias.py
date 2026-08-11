"""日本語疾患名 -> 英語ラベルの簡易対応表。

本システムはLLMによるEntity抽出を行わない(ルールベースMVP)ため、日本語クエリを
MONDO/HPO/HGNCの英語ラベルにマッチさせる代わりの最小限のブリッジとして用意する。
将来 Knowledge Agent にLLMベースの自然言語Entity認識(仕様書 §6 Step1)を追加する際は
このモジュールを置き換える。ここに無い語は英語ラベルへの fuzzy match にフォールバックする。
"""
from __future__ import annotations

JA_TO_EN_DISEASE = {
    "1型糖尿病": "type 1 diabetes mellitus",
    "i型糖尿病": "type 1 diabetes mellitus",
    "2型糖尿病": "type 2 diabetes mellitus",
    "ii型糖尿病": "type 2 diabetes mellitus",
    "糖尿病": "diabetes mellitus",
    "嚢胞性線維症": "cystic fibrosis",
    "のう胞性線維症": "cystic fibrosis",
    "多発性硬化症": "multiple sclerosis",
    "関節リウマチ": "rheumatoid arthritis",
    "アルツハイマー病": "Alzheimer disease",
    "アルツハイマー型認知症": "Alzheimer disease",
    "パーキンソン病": "Parkinson disease",
    "統合失調症": "schizophrenia",
    "喘息": "asthma",
    "気管支喘息": "asthma",
    "乳がん": "breast cancer",
    "乳癌": "breast cancer",
    "肺がん": "lung cancer",
    "肺癌": "lung cancer",
    "高血圧": "hypertension",
    "てんかん": "epilepsy",
    "筋萎縮性側索硬化症": "amyotrophic lateral sclerosis",
    "全身性エリテマトーデス": "systemic lupus erythematosus",
    "潰瘍性大腸炎": "ulcerative colitis",
    "クローン病": "Crohn disease",
    "ダウン症候群": "Down syndrome",
    "ダウン症": "Down syndrome",
    "血友病": "hemophilia",
    "鎌状赤血球症": "sickle cell anemia",
    "甲状腺機能亢進症": "hyperthyroidism",
    "甲状腺機能低下症": "hypothyroidism",
    "肥満": "obesity",
    "骨粗鬆症": "osteoporosis",
}


def translate_disease_query(query: str) -> str:
    """辞書に一致すれば英語ラベルを返す。一致しなければ元のクエリをそのまま返す。"""
    key = query.strip().lower()
    return JA_TO_EN_DISEASE.get(key, query)

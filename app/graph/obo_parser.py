"""OBO Flat File (format-version 1.2) の軽量パーサー。

MONDO / HPO / ChEBI で共通のスタンザ構造を持つため、外部ライブラリ (obonet 等) に
依存せず、この1ファイルで [Term] スタンザを辞書に変換する。

対応タグ: id, name, def, is_obsolete, synonym, xref, is_a, relationship, subset, alt_id
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterator, Optional

_TRAILING_RE = re.compile(r"^(?P<main>.*?)(?:\s*\{(?P<qual>[^}]*)\})?(?:\s*!\s*(?P<comment>.*))?$")
_QUAL_KV_RE = re.compile(r'(\w[\w-]*)\s*=\s*"([^"]*)"')
_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _split_trailing(value: str) -> tuple[str, dict, Optional[str]]:
    """'TARGET {k="v", ...} ! comment' -> (TARGET, {k: v}, comment)"""
    m = _TRAILING_RE.match(value)
    main = (m.group("main") or "").strip()
    qual_raw = m.group("qual") or ""
    comment = m.group("comment")
    qualifiers = {k: v for k, v in _QUAL_KV_RE.findall(qual_raw)}
    return main, qualifiers, comment


@dataclass
class XrefEntry:
    id: str
    qualifiers: dict = field(default_factory=dict)


@dataclass
class RelEntry:
    predicate: str
    target: str
    qualifiers: dict = field(default_factory=dict)
    comment: Optional[str] = None


@dataclass
class Term:
    id: str = ""
    name: str = ""
    definition: str = ""
    is_obsolete: bool = False
    synonyms: list[str] = field(default_factory=list)
    xrefs: list[XrefEntry] = field(default_factory=list)
    is_a: list[RelEntry] = field(default_factory=list)
    relationship: list[RelEntry] = field(default_factory=list)
    subsets: list[str] = field(default_factory=list)
    alt_ids: list[str] = field(default_factory=list)


def _new_term() -> Term:
    return Term()


def iter_terms(path: str, encoding: str = "utf-8") -> Iterator[Term]:
    """OBOファイルを1パスでストリーム処理し、[Term]ごとにTermを生成する。

    [Typedef] 等の他スタンザは無視する。
    """
    cur: Optional[Term] = None
    with open(path, encoding=encoding, errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n").rstrip("\r")
            if line == "[Term]":
                if cur is not None:
                    yield cur
                cur = _new_term()
                continue
            if line.startswith("[") and line.endswith("]"):
                if cur is not None:
                    yield cur
                cur = None
                continue
            if cur is None or not line.strip():
                continue
            if ":" not in line:
                continue
            tag, _, value = line.partition(":")
            tag = tag.strip()
            value = value.strip()

            if tag == "id":
                cur.id = value
            elif tag == "name":
                cur.name = value
            elif tag == "def":
                m = _QUOTED_RE.search(value)
                cur.definition = m.group(1) if m else value
            elif tag == "is_obsolete":
                cur.is_obsolete = value.lower() == "true"
            elif tag == "synonym":
                m = _QUOTED_RE.search(value)
                if m:
                    cur.synonyms.append(m.group(1))
            elif tag == "xref":
                main, qual, _ = _split_trailing(value)
                if main:
                    cur.xrefs.append(XrefEntry(id=main, qualifiers=qual))
            elif tag == "is_a":
                main, qual, comment = _split_trailing(value)
                if main:
                    cur.is_a.append(RelEntry(predicate="is_a", target=main, qualifiers=qual, comment=comment))
            elif tag == "relationship":
                # "PREDICATE TARGET {qual} ! comment"
                parts = value.split(None, 1)
                if len(parts) == 2:
                    predicate, rest = parts
                    target, qual, comment = _split_trailing(rest)
                    if target:
                        cur.relationship.append(
                            RelEntry(predicate=predicate, target=target, qualifiers=qual, comment=comment)
                        )
            elif tag == "subset":
                main, _, _ = _split_trailing(value)
                if main:
                    cur.subsets.append(main)
            elif tag == "alt_id":
                cur.alt_ids.append(value)
    if cur is not None:
        yield cur


def get_header(path: str, encoding: str = "utf-8") -> dict:
    """[Term]より前のヘッダー行から data-version 等を取得する。"""
    header = {}
    with open(path, encoding=encoding, errors="replace") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n").rstrip("\r")
            if line == "[Term]" or (line.startswith("[") and line.endswith("]")):
                break
            if ":" in line:
                tag, _, value = line.partition(":")
                tag = tag.strip()
                if tag in ("format-version", "data-version", "ontology", "date"):
                    header[tag] = value.strip()
    return header

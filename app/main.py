"""MKGR-Agent CLI エントリポイント (仕様書 §26 相当、REST化前のCLI版)。

使用例:
    python -m app.main "1型糖尿病に関連する表現型と遺伝子を調べて"
    python -m app.main --json "1型糖尿病とは何か"
    python -m app.main --build-rdf
"""
from __future__ import annotations

import argparse
import json
import sys


def _setup_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


def main() -> None:
    _setup_stdout()
    parser = argparse.ArgumentParser(description="Medical Knowledge Graph Research Agent (MKGR-Agent)")
    parser.add_argument("query", nargs="?", help="自然言語の質問")
    parser.add_argument("--json", action="store_true", help="JSON形式で出力する")
    parser.add_argument("--build-rdf", action="store_true", help="RDFストアを再構築する")
    args = parser.parse_args()

    if args.build_rdf:
        from app.graph.build_rdf import main as build_main

        build_main()
        return

    if not args.query:
        parser.print_help()
        return

    from app.orchestrator import Orchestrator

    orchestrator = Orchestrator()
    result = orchestrator.run(args.query)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["answer"])


if __name__ == "__main__":
    main()

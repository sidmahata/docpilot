"""The `docpilot` command line: `ingest <docs_dir>`, `search "question"`, `ask "question"`."""

import argparse
from pathlib import Path

from docpilot.ask import ask
from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.ingest import ingest
from docpilot.llm import make_client
from docpilot.search import search


def cmd_ingest(args: argparse.Namespace) -> None:
    settings = load_settings()
    with connect(settings.database_url) as conn:
        embedded = ingest(conn, args.docs_dir.expanduser(), batch_size=args.batch_size)
    print(f"Embedded {embedded} new or changed chunks.")


def cmd_search(args: argparse.Namespace) -> None:
    settings = load_settings()
    with connect(settings.database_url) as conn:
        results = search(conn, args.question, k=args.k)
    for rank, r in enumerate(results, start=1):
        path = " > ".join(r.chunk.heading_path)
        print(f"{rank}. {r.distance:.3f}  {r.chunk.doc}#{r.chunk.anchor}  ({path})")


def cmd_ask(args: argparse.Namespace) -> None:
    settings = load_settings()
    client = make_client(settings)
    with connect(settings.database_url) as conn:
        answer = ask(conn, client, settings.model, args.question, k=args.k)
    print(answer.text)
    if answer.sources:
        print("\nSources:")
        for n, r in enumerate(answer.sources, start=1):
            print(f"[{n}] {r.chunk.doc}#{r.chunk.anchor}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="docpilot", description="Docs assistant with RAG."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser(
        "ingest", help="chunk, embed and store a folder of markdown docs"
    )
    p.add_argument("docs_dir", type=Path, help="folder containing the .md files")
    p.add_argument(
        "--batch-size", type=int, default=32, help="chunks per embedding request"
    )
    p.set_defaults(func=cmd_ingest)

    p = commands.add_parser(
        "search", help="find the doc sections closest to a question"
    )
    p.add_argument("question", help="the question, in quotes")
    p.add_argument("-k", type=int, default=5, help="how many results to show")
    p.set_defaults(func=cmd_search)

    p = commands.add_parser("ask", help="answer a question from the docs, with sources")
    p.add_argument("question", help="the question, in quotes")
    p.add_argument(
        "-k", type=int, default=5, help="how many sections to give the model"
    )
    p.set_defaults(func=cmd_ask)

    args = parser.parse_args()
    args.func(args)

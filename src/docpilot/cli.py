"""The `docpilot` command line: `docpilot ingest <docs_dir>`, more commands later."""

import argparse
from pathlib import Path

from docpilot.config import load_settings
from docpilot.db import connect
from docpilot.ingest import ingest


def cmd_ingest(args: argparse.Namespace) -> None:
    settings = load_settings()
    with connect(settings.database_url) as conn:
        embedded = ingest(conn, args.docs_dir.expanduser(), batch_size=args.batch_size)
    print(f"Embedded {embedded} new or changed chunks.")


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

    args = parser.parse_args()
    args.func(args)

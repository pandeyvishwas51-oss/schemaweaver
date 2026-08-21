"""CLI for SchemaWeaver: infer a merged schema from JSON documents."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .discover import SchemaWeaver

DEMO_DOCS = [
    {"product_name": "Widget", "cost": 9.99, "image_url": "http://x/a.jpg"},
    {"title": "Gadget", "price": 12.5, "img": "http://x/b.jpg", "brand": "Acme"},
    {"name": "Thing", "amount": 4, "thumbnail": "http://x/c.jpg", "rating": 4.5},
    {"title": "Other", "price": 1.0},
]


def main(argv: list[str] | None = None) -> None:
    """Print a discovered schema as JSON, then list generated Pydantic fields.

    With no arguments, runs the built-in four-document product demo.
    Pass a JSON file of objects, or ``--stdin``, to use your own samples.
    Schema JSON goes to stdout. The Pydantic field list goes to stderr
    so you can pipe the schema.
    """
    parser = argparse.ArgumentParser(
        prog="schemaweaver",
        description="Discover a merged JSON schema from extracted page dicts.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="JSON file containing an array of objects. Omit for the built-in demo.",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read a JSON array from stdin.",
    )
    parser.add_argument(
        "--min-frequency",
        type=float,
        default=0.3,
        help="Drop fields that appear in fewer than this fraction of documents (default: 0.3).",
    )
    parser.add_argument(
        "--model-name",
        default="Product",
        help="Name of the generated Pydantic model (default: Product).",
    )
    args = parser.parse_args(argv)

    if args.stdin and args.path:
        raise SystemExit("Pass a file path or --stdin, not both.")

    if args.stdin:
        docs = json.load(sys.stdin)
    elif args.path:
        docs = json.loads(Path(args.path).read_text(encoding="utf-8"))
    else:
        docs = DEMO_DOCS

    if not isinstance(docs, list):
        raise SystemExit("Input must be a JSON array of objects.")

    schema = SchemaWeaver(min_frequency=args.min_frequency).fit(docs)
    print(schema.model_dump_json(indent=2), flush=True)
    Model = schema.to_pydantic_model(args.model_name)
    print("Pydantic fields:", list(Model.model_fields.keys()), file=sys.stderr)


if __name__ == "__main__":
    main()

"""CLI demo for SchemaWeaver."""

from __future__ import annotations

import json

from src.schemaweaver.discover import SchemaWeaver


def main():
    docs = [
        {"product_name": "Widget", "cost": 9.99, "image_url": "http://x/a.jpg"},
        {"title": "Gadget", "price": 12.5, "img": "http://x/b.jpg", "brand": "Acme"},
        {"name": "Thing", "amount": 4, "thumbnail": "http://x/c.jpg", "rating": 4.5},
        {"title": "Other", "price": 1.0},
    ]
    schema = SchemaWeaver(min_frequency=0.4).fit(docs)
    print(schema.model_dump_json(indent=2))
    Model = schema.to_pydantic_model("Product")
    print("Pydantic fields:", list(Model.model_fields.keys()))


if __name__ == "__main__":
    main()

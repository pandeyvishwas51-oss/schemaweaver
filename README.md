# SchemaWeaver

Discover a **merged JSON schema** from messy web extractions — without defining fields up front.

Maps `cost` / `amount` / `sale_price` → `price`, `product_name` / `title` → `title`, etc., then emits frequency, confidence, aliases, and a generated **Pydantic** model.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest tests/ -v
python -m src.schemaweaver.cli
```

## Usage

```python
from src.schemaweaver.discover import SchemaWeaver

docs = [
    {"product_name": "Widget", "cost": 9.99},
    {"title": "Gadget", "price": 12.5, "brand": "Acme"},
]
schema = SchemaWeaver(min_frequency=0.4).fit(docs)
print(schema.model_dump_json(indent=2))
Product = schema.to_pydantic_model("Product")
```

## Why it exists

LLM extractors need schemas. Most open-source tools require you to define them. SchemaWeaver **induces** a working schema from samples.

## License

MIT

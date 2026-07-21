from src.schemaweaver.discover import SchemaWeaver
from src.schemaweaver.normalize import canonical_field


def test_canonical_synonyms():
    assert canonical_field("sale_price") == "price"
    assert canonical_field("product_name") == "title"


def test_discover_merges_fields():
    docs = [
        {"product_name": "A", "cost": 1},
        {"title": "B", "price": 2},
        {"name": "C", "amount": 3, "brand": "X"},
    ]
    schema = SchemaWeaver(min_frequency=0.5).fit(docs)
    names = {f.name for f in schema.fields}
    assert "title" in names
    assert "price" in names
    Model = schema.to_pydantic_model()
    assert "title" in Model.model_fields

import json

from pydantic import BaseModel

from schemaweaver import SchemaWeaver, canonical_field, merge_keys, normalize_key
from schemaweaver.cli import main


def test_canonical_synonyms():
    assert canonical_field("sale_price") == "price"
    assert canonical_field("product_name") == "title"
    assert canonical_field("Sale Price") == "price"
    assert canonical_field("image_url") == "image"
    assert canonical_field("id") == "sku"
    assert canonical_field("foo_bar") == "foo_bar"


def test_normalize_key():
    assert normalize_key("  Product Name ") == "product_name"
    assert normalize_key("sale-price") == "sale_price"


def test_merge_keys():
    grouped = merge_keys(["cost", "amount", "title", "product_name"])
    assert grouped["price"] == ["cost", "amount"]
    assert grouped["title"] == ["title", "product_name"]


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
    assert "brand" not in names
    Model = schema.to_pydantic_model()
    assert "title" in Model.model_fields


def test_empty_documents():
    schema = SchemaWeaver().fit([])
    assert schema.fields == []
    assert schema.n_documents == 0
    Model = schema.to_pydantic_model("Empty")
    assert Model.model_fields == {}


def test_mixed_numeric_types_become_float():
    docs = [{"cost": 9.99}, {"amount": 4}, {"price": 1}]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    price = next(f for f in schema.fields if f.name == "price")
    assert set(price.types) == {"float", "int"}
    Model = schema.to_pydantic_model()
    assert Model.model_fields["price"].annotation == float | None


def test_list_and_dict_types():
    docs = [
        {"tags": ["a", "b"], "meta": {"k": 1}},
        {"tags": ["c"], "meta": {"k": 2}},
    ]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    Model = schema.to_pydantic_model()
    assert Model.model_fields["tags"].annotation == list | None
    assert Model.model_fields["meta"].annotation == dict | None
    assert issubclass(Model, BaseModel)


def test_cli_demo(capsys):
    main([])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    names = {f["name"] for f in payload["fields"]}
    assert names == {"price", "title", "image"}
    assert payload["n_documents"] == 4
    assert "title" in captured.err

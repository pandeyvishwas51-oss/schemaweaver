"""Edge cases for SchemaWeaver.fit and DiscoveredSchema.to_pydantic_model."""

from collections import UserDict
from datetime import date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from schemaweaver import DiscoveredSchema, SchemaField, SchemaWeaver
from schemaweaver.discover import _annotation_from_typenames


def test_fit_empty_list_and_empty_dicts():
    empty = SchemaWeaver().fit([])
    assert empty.fields == []
    assert empty.n_documents == 0

    blanks = SchemaWeaver().fit([{}, {}, {}])
    assert blanks.fields == []
    assert blanks.n_documents == 3


def test_fit_rejects_none_and_single_mapping():
    with pytest.raises(TypeError, match="sequence of mappings"):
        SchemaWeaver().fit(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of mappings"):
        SchemaWeaver().fit({"price": 1})  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of mappings"):
        SchemaWeaver().fit("hello")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of mappings"):
        SchemaWeaver().fit(b"[]")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of mappings"):
        SchemaWeaver().fit(42)  # type: ignore[arg-type]


def test_fit_rejects_non_mapping_items():
    with pytest.raises(TypeError, match=r"documents\[0\] must be a mapping"):
        SchemaWeaver().fit([None])  # type: ignore[list-item]
    with pytest.raises(TypeError, match=r"documents\[1\] must be a mapping"):
        SchemaWeaver().fit([{"a": 1}, "x"])  # type: ignore[list-item]
    with pytest.raises(TypeError, match=r"documents\[0\] must be a mapping"):
        SchemaWeaver().fit([[{"a": 1}]])  # type: ignore[list-item]


def test_fit_rejects_non_string_keys():
    with pytest.raises(TypeError, match="keys must be strings"):
        SchemaWeaver().fit([{1: "x"}])  # type: ignore[dict-item]


def test_fit_accepts_iterator_and_tuple():
    docs = ({"title": "A"}, {"name": "B"})
    from_tuple = SchemaWeaver(min_frequency=1.0).fit(docs)
    from_iter = SchemaWeaver(min_frequency=1.0).fit(iter([{"title": "A"}, {"name": "B"}]))
    assert from_tuple.n_documents == 2
    assert from_iter.n_documents == 2
    assert {f.name for f in from_tuple.fields} == {"title"}
    assert {f.name for f in from_iter.fields} == {"title"}


def test_fit_accepts_mapping_subclass():
    schema = SchemaWeaver(min_frequency=1.0).fit([UserDict({"cost": 3})])
    assert schema.fields[0].name == "price"
    assert schema.fields[0].examples == [3]


def test_fit_skips_keys_that_normalize_to_empty():
    schema = SchemaWeaver(min_frequency=0.0).fit(
        [{"!!!": 1, "名称": 2, "🔥": 3, "price": 9}, {"???": 4, "cost": 8}]
    )
    names = [f.name for f in schema.fields]
    assert "" not in names
    assert names == ["price"]
    assert schema.n_documents == 2


def test_fit_none_values_and_missing_fields():
    schema = SchemaWeaver(min_frequency=0.0).fit(
        [{"title": None, "extra": "keep"}, {"title": None}, {"price": 1}]
    )
    by_name = {f.name: f for f in schema.fields}
    assert by_name["title"].types == ["NoneType"]
    assert by_name["title"].examples == []
    assert by_name["title"].frequency == pytest.approx(0.667)
    assert by_name["extra"].frequency == pytest.approx(0.333)
    assert by_name["price"].examples == [1]


def test_fit_extra_and_missing_keys_across_docs():
    schema = SchemaWeaver(min_frequency=0.5).fit(
        [
            {"title": "A", "price": 1, "color": "red"},
            {"name": "B", "amount": 2},
            {"heading": "C"},
        ]
    )
    names = {f.name for f in schema.fields}
    assert names == {"title", "price"}
    title = next(f for f in schema.fields if f.name == "title")
    assert title.frequency == 1.0
    assert title.aliases == ["heading", "name", "title"]
    assert "color" not in names


def test_fit_first_canonical_value_wins_in_one_document():
    schema = SchemaWeaver(min_frequency=1.0).fit(
        [{"product_name": "first", "title": "second"}]
    )
    title = schema.fields[0]
    assert title.examples == ["first"]
    assert title.aliases == ["product_name", "title"]
    assert title.frequency == 1.0


def test_fit_examples_cap_at_three_non_null():
    docs = [{"sku": None}, {"id": 1}, {"product_id": 2}, {"asin": 3}, {"item_id": 4}]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    sku = schema.fields[0]
    assert sku.examples == [1, 2, 3]
    assert sku.name == "sku"


def test_min_frequency_boundaries():
    docs = [{"a": 1}, {"b": 2}, {"a": 3}]
    kept = SchemaWeaver(min_frequency=0.0).fit(docs)
    assert {f.name for f in kept.fields} == {"a", "b"}

    half = SchemaWeaver(min_frequency=0.5).fit(docs)
    assert {f.name for f in half.fields} == {"a"}

    all_docs = SchemaWeaver(min_frequency=1.0).fit([{"a": 1}, {"a": 2}])
    assert {f.name for f in all_docs.fields} == {"a"}

    none_kept = SchemaWeaver(min_frequency=1.0).fit(docs)
    assert none_kept.fields == []


def test_min_frequency_rejects_out_of_range():
    with pytest.raises(TypeError, match="must be a number"):
        SchemaWeaver(min_frequency="0.3")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be a number"):
        SchemaWeaver(min_frequency=True)  # type: ignore[arg-type]
    for bad in (-0.01, 1.01, float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError, match=r"\[0, 1\]"):
            SchemaWeaver(min_frequency=bad)


def test_fit_numeric_boundaries_and_dates():
    docs = [
        {"n": 0, "when": datetime.min, "day": date.min},
        {"n": -1, "when": datetime.max, "day": date.max},
        {"n": 2**256, "when": datetime(1970, 1, 1), "day": date(9999, 12, 31)},
    ]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    by_name = {f.name: f for f in schema.fields}
    assert by_name["n"].examples[0] == 0
    assert by_name["n"].examples[1] == -1
    assert by_name["n"].types == ["int"]
    Model = schema.to_pydantic_model("Bounds")
    assert Model.model_fields["when"].annotation == str | None
    assert Model.model_fields["day"].annotation == str | None


def test_fit_unicode_values_preserved():
    docs = [
        {"title": "价格 🔥 café"},
        {"name": "a\x00b"},
        {"heading": "\u202eRTL"},
    ]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    title = schema.fields[0]
    assert title.examples == ["价格 🔥 café", "a\x00b", "\u202eRTL"]


def test_fit_bool_decimal_and_bytes_values():
    docs = [
        {"flag": True, "amt": Decimal("1.5"), "raw": b"abc"},
        {"flag": False, "amt": Decimal("2.0"), "raw": b""},
    ]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    Model = schema.to_pydantic_model("Mix")
    assert Model.model_fields["flag"].annotation == bool | None
    assert Model.model_fields["amt"].annotation == str | None
    assert Model.model_fields["raw"].annotation == str | None


def test_mixed_bool_and_int_become_str():
    schema = SchemaWeaver(min_frequency=1.0).fit([{"a": True}, {"a": 1}])
    Model = schema.to_pydantic_model()
    assert Model.model_fields["a"].annotation == str | None


def test_to_pydantic_model_rejects_bad_names():
    schema = DiscoveredSchema(fields=[], n_documents=0, coverage_threshold=0.3)
    with pytest.raises(TypeError, match="must be a str"):
        schema.to_pydantic_model(None)  # type: ignore[arg-type]
    for bad in ("", "123", "My-Model", "My Model", "class-name"):
        with pytest.raises(ValueError, match="valid Python identifier"):
            schema.to_pydantic_model(bad)


def test_to_pydantic_model_rejects_empty_field_name():
    schema = DiscoveredSchema(
        fields=[
            SchemaField(
                name="",
                types=["int"],
                frequency=1.0,
                examples=[1],
                aliases=[""],
                confidence=1.0,
            )
        ],
        n_documents=1,
        coverage_threshold=0.0,
    )
    with pytest.raises(ValueError, match="empty name"):
        schema.to_pydantic_model()


def test_schema_field_missing_and_wrong_types():
    with pytest.raises(ValidationError):
        SchemaField()  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        SchemaField(
            name="price",
            types="int",  # type: ignore[arg-type]
            frequency=1.0,
            confidence=1.0,
        )
    with pytest.raises(ValidationError):
        DiscoveredSchema(fields="nope", n_documents=0, coverage_threshold=0.3)  # type: ignore[arg-type]


def test_model_config_field_is_renamed_for_pydantic():
    schema = SchemaWeaver(min_frequency=1.0).fit(
        [{"model_config": "a"}, {"model_config": "b"}]
    )
    assert schema.fields[0].name == "model_config"
    Model = schema.to_pydantic_model("Cfg")
    assert "f_model_config" in Model.model_fields
    assert "model_config" not in Model.model_fields


def test_annotation_helper_none_and_empty():
    assert _annotation_from_typenames([]) == str | None
    assert _annotation_from_typenames(["NoneType"]) == str | None
    assert _annotation_from_typenames(["int"]) == int | None
    assert _annotation_from_typenames(["float"]) == float | None

"""Large-input checks: correctness under thousands of documents and long strings."""

import time

from schemaweaver import SchemaWeaver, canonical_field


def test_thousands_of_documents_stay_correct_and_finish():
    n = 4000
    docs = []
    for i in range(n):
        doc = {
            "product_name" if i % 2 == 0 else "title": f"item-{i}",
            "cost" if i % 3 == 0 else "price": i,
        }
        if i % 5 == 0:
            doc["brand"] = "Acme"
        if i % 7 == 0:
            doc["rare_junk"] = i
        docs.append(doc)

    start = time.perf_counter()
    schema = SchemaWeaver(min_frequency=0.2).fit(docs)
    elapsed = time.perf_counter() - start
    assert elapsed < 8, f"fit on {n} documents took {elapsed:.2f}s"

    by_name = {f.name: f for f in schema.fields}
    assert schema.n_documents == n
    assert by_name["title"].frequency == 1.0
    assert by_name["price"].frequency == 1.0
    assert by_name["brand"].frequency == round(800 / n, 3)
    assert "rare_junk" not in by_name
    assert by_name["title"].examples == ["item-0", "item-1", "item-2"]
    assert len(by_name["title"].aliases) == 2

    Model = schema.to_pydantic_model("Catalog")
    assert set(Model.model_fields) >= {"title", "price", "brand"}


def test_wide_documents_with_many_keys():
    docs = [{f"field_{j}": j for j in range(80)} for _ in range(200)]
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    assert schema.n_documents == 200
    assert len(schema.fields) == 80
    assert schema.fields[0].frequency == 1.0
    names = [f.name for f in schema.fields]
    assert names == sorted(names)  # all freq 1.0, so name order


def test_very_long_strings_do_not_hang():
    blob = (" inflatable-widget-名称🔥" * 4000)
    assert len(blob) > 50_000
    docs = [{"title": blob, "desc": blob[:10_000]} for _ in range(50)]
    start = time.perf_counter()
    schema = SchemaWeaver(min_frequency=1.0).fit(docs)
    elapsed = time.perf_counter() - start
    assert elapsed < 5, f"long-string fit took {elapsed:.2f}s"
    title = next(f for f in schema.fields if f.name == "title")
    assert title.examples[0] == blob
    assert title.examples[0].endswith("🔥")


def test_very_long_keys_normalize_and_merge():
    long_name = "product_name" + ("x" * 5000)
    docs = [{long_name: "A"}, {"title": "B"}]
    schema = SchemaWeaver(min_frequency=0.0).fit(docs)
    names = {f.name for f in schema.fields}
    assert canonical_field(long_name) in names
    assert "title" in names
    assert schema.n_documents == 2


def test_min_frequency_zero_keeps_singleton_among_thousands():
    docs = [{"sku": i} for i in range(2000)]
    docs[0]["only_once"] = "keep"
    schema = SchemaWeaver(min_frequency=0.0).fit(docs)
    by_name = {f.name: f for f in schema.fields}
    assert by_name["only_once"].frequency == round(1 / 2000, 3)
    assert by_name["only_once"].examples == ["keep"]

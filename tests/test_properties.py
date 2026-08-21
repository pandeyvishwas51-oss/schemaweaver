"""Property-based tests for normalize, merge, and schema discovery."""

import re
from collections import defaultdict

from hypothesis import given, settings, strategies as st

from schemaweaver import SchemaWeaver, canonical_field, merge_keys, normalize_key
from schemaweaver.normalize import SYNONYMS

SNAKE_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")

text_keys = st.text(max_size=40)
simple_values = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**12), max_value=10**12),
    st.floats(allow_nan=False, allow_infinity=False, width=64),
    st.text(max_size=40),
)
document = st.dictionaries(text_keys, simple_values, max_size=12)
documents = st.lists(document, max_size=25)


@settings(max_examples=150, deadline=800)
@given(text_keys)
def test_normalize_key_is_snake_or_empty(key: str):
    out = normalize_key(key)
    assert isinstance(out, str)
    assert out == "" or SNAKE_RE.fullmatch(out)
    assert "__" not in out
    assert not out.startswith("_")
    assert not out.endswith("_")
    assert normalize_key(out) == out


@settings(max_examples=150, deadline=800)
@given(text_keys)
def test_canonical_field_is_idempotent(key: str):
    once = canonical_field(key)
    assert canonical_field(once) == once
    if once:
        assert once in SYNONYMS or once == normalize_key(key)


@settings(max_examples=120, deadline=800)
@given(st.lists(text_keys, max_size=30))
def test_merge_keys_partitions_nonempty_raw_keys(keys: list[str]):
    grouped = merge_keys(keys)
    assert "" not in grouped
    kept = [raw for raw in keys if canonical_field(raw)]
    seen: set[str] = set()
    unique_kept: list[str] = []
    for raw in kept:
        if raw not in seen:
            unique_kept.append(raw)
            seen.add(raw)
    flat: list[str] = []
    for canon, raws in grouped.items():
        assert canonical_field(canon) == canon
        expected_group = [k for k in unique_kept if canonical_field(k) == canon]
        assert raws == expected_group
        for raw in raws:
            assert canonical_field(raw) == canon
            flat.append(raw)
    assert set(flat) == set(unique_kept)
    assert len(flat) == len(unique_kept)


@settings(max_examples=80, deadline=1500)
@given(documents, st.floats(min_value=0.0, max_value=1.0, allow_nan=False))
def test_fit_invariants(docs: list[dict], min_frequency: float):
    schema = SchemaWeaver(min_frequency=min_frequency).fit(docs)
    assert schema.n_documents == len(docs)
    assert schema.coverage_threshold == min_frequency
    assert all(f.name for f in schema.fields)
    assert [f.name for f in schema.fields] == [
        f.name for f in sorted(schema.fields, key=lambda f: (-f.frequency, f.name))
    ]

    n = len(docs)
    counts: dict[str, int] = defaultdict(int)
    alias_sets: dict[str, set[str]] = defaultdict(set)
    for doc in docs:
        seen: set[str] = set()
        for raw in doc:
            c = canonical_field(raw)
            if not c:
                continue
            alias_sets[c].add(raw)
            if c not in seen:
                counts[c] += 1
                seen.add(c)

    by_name = {f.name: f for f in schema.fields}
    for name, count in counts.items():
        freq = count / n if n else 0.0
        if freq < min_frequency:
            assert name not in by_name
            continue
        field = by_name[name]
        assert field.frequency == round(freq, 3)
        assert field.aliases == sorted(alias_sets[name])
        assert field.confidence == round(min(1.0, freq + 0.1 * len(alias_sets[name])), 3)
        assert len(field.examples) <= 3
        assert all(v is not None for v in field.examples)

    Model = schema.to_pydantic_model("PropModel")
    assert len(Model.model_fields) == len(schema.fields)
    Model()

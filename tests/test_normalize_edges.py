"""Edge cases for key normalization, synonym mapping, and merge_keys."""

import pytest

from schemaweaver import SYNONYMS, canonical_field, merge_keys, normalize_key


def test_normalize_empty_and_punctuation():
    assert normalize_key("") == ""
    assert normalize_key("   ") == ""
    assert normalize_key("!!!") == ""
    assert normalize_key("___") == ""
    assert normalize_key("---") == ""


def test_normalize_unicode_emoji_and_controls():
    assert normalize_key("🔥price") == "price"
    assert normalize_key("Café Price") == "caf_price"
    assert normalize_key("名称") == ""
    assert normalize_key("a\x00b") == "a_b"
    assert normalize_key("a\nb\tc") == "a_b_c"
    assert normalize_key("price\u202e") == "price"
    assert normalize_key("naïve_title") == "na_ve_title"


def test_normalize_idempotent_on_already_snake():
    assert normalize_key("sale_price") == "sale_price"
    assert normalize_key("__foo__") == "foo"
    assert normalize_key("foo--bar") == "foo_bar"


def test_normalize_rejects_non_strings():
    for bad in (None, 123, 1.5, b"price", ["price"], {"k": "v"}, True):
        with pytest.raises(TypeError, match="must be a str"):
            normalize_key(bad)  # type: ignore[arg-type]


def test_canonical_field_empty_stays_empty():
    assert canonical_field("") == ""
    assert canonical_field("!!!") == ""


def test_canonical_field_rejects_non_strings():
    with pytest.raises(TypeError, match="must be a str"):
        canonical_field(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be a str"):
        canonical_field(1)  # type: ignore[arg-type]


def test_canonical_field_unknown_keeps_normalized():
    assert canonical_field("  Foo-Bar ") == "foo_bar"
    assert canonical_field("SKU") == "sku"
    assert canonical_field("PRICE") == "price"


def test_synonym_groups_do_not_overlap():
    seen: dict[str, str] = {}
    for canon, group in SYNONYMS.items():
        assert canon.isidentifier()
        for token in group:
            assert token not in seen, f"{token} sits in both {seen.get(token)} and {canon}"
            seen[token] = canon


def test_merge_keys_empty_and_duplicates():
    assert merge_keys([]) == {}
    assert merge_keys(["cost", "cost", "price"]) == {"price": ["cost", "price"]}
    assert merge_keys(("amount", "title")) == {"price": ["amount"], "title": ["title"]}


def test_merge_keys_skips_empty_canonical_names():
    assert merge_keys(["!!!", "名称", "🔥"]) == {}
    grouped = merge_keys(["cost", "!!!", "title"])
    assert grouped == {"price": ["cost"], "title": ["title"]}
    assert "" not in grouped


def test_merge_keys_rejects_string_and_none():
    with pytest.raises(TypeError, match="sequence of strings"):
        merge_keys(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of strings"):
        merge_keys("cost")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of strings"):
        merge_keys(b"cost")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="sequence of strings"):
        merge_keys(123)  # type: ignore[arg-type]


def test_merge_keys_rejects_non_string_items():
    with pytest.raises(TypeError, match="must be a str"):
        merge_keys(["cost", 1])  # type: ignore[list-item]

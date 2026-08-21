"""Field name normalization and synonym clustering."""

from __future__ import annotations

import re
from typing import Dict, Iterable, List

SYNONYMS = {
    "price": {"price", "cost", "amount", "sale_price", "saleprice", "mrp", "value"},
    "title": {"title", "name", "product_name", "productname", "heading"},
    "description": {"description", "desc", "details", "body", "summary"},
    "url": {"url", "link", "href", "product_url", "permalink"},
    "image": {"image", "img", "image_url", "thumbnail", "photo"},
    "rating": {"rating", "stars", "score", "review_score"},
    "reviews": {"reviews", "review_count", "num_reviews", "ratings_count"},
    "sku": {"sku", "id", "product_id", "asin", "item_id"},
    "brand": {"brand", "manufacturer", "maker"},
    "availability": {"availability", "in_stock", "stock", "inventory"},
}


def _require_str_key(key: object, label: str = "key") -> str:
    if not isinstance(key, str):
        raise TypeError(f"{label} must be a str, got {type(key).__name__}")
    return key


def normalize_key(key: str) -> str:
    """Return a lowercase snake_case key.

    Strips edges, lowercases, and replaces each run of non-alphanumeric
    characters with a single underscore. ``"Sale Price"`` becomes
    ``sale_price``.
    """
    k = _require_str_key(key).strip().lower()
    k = re.sub(r"[^a-z0-9]+", "_", k)
    return k.strip("_")


def canonical_field(key: str) -> str:
    """Map a raw key onto a canonical name using :data:`SYNONYMS`.

    Unknown keys keep their normalized form. ``"id"`` maps to ``sku``
    because that token sits in the SKU group.
    """
    k = normalize_key(key)
    for canon, group in SYNONYMS.items():
        if k in group or k == canon:
            return canon
    return k


def merge_keys(keys: Iterable[str]) -> Dict[str, List[str]]:
    """Map canonical names to the observed raw keys that collapsed into them.

    Keys that normalize to an empty string are omitted. A string is not
    treated as a sequence of single-character keys.
    """
    if keys is None or isinstance(keys, (str, bytes)):
        raise TypeError("keys must be a sequence of strings")
    try:
        raw_keys = keys if isinstance(keys, list) else list(keys)
    except TypeError as exc:
        raise TypeError("keys must be a sequence of strings") from exc

    out: Dict[str, List[str]] = {}
    for raw in raw_keys:
        _require_str_key(raw, "keys items")
        c = canonical_field(raw)
        if not c:
            continue
        out.setdefault(c, [])
        if raw not in out[c]:
            out[c].append(raw)
    return out

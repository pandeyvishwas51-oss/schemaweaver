"""Infer a merged schema from a list of extracted page dicts."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Type

from pydantic import BaseModel, Field, create_model

from .normalize import canonical_field


def _annotation_from_typenames(type_names: List[str]) -> type:
    """Pick a single Optional annotation from observed ``type(v).__name__`` values."""
    names = {n for n in type_names if n != "NoneType"}
    if not names:
        return Optional[str]  # type: ignore[return-value]
    if names <= {"int"}:
        return Optional[int]  # type: ignore[return-value]
    if names <= {"float", "int"}:
        return Optional[float]  # type: ignore[return-value]
    if names <= {"bool"}:
        return Optional[bool]  # type: ignore[return-value]
    if names <= {"list"}:
        return Optional[list]  # type: ignore[return-value]
    if names <= {"dict"}:
        return Optional[dict]  # type: ignore[return-value]
    return Optional[str]  # type: ignore[return-value]


class SchemaField(BaseModel):
    """One canonical field after synonym merge and frequency filtering."""

    name: str
    types: List[str]
    frequency: float
    examples: List[Any] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    confidence: float


class DiscoveredSchema(BaseModel):
    """Result of :meth:`SchemaWeaver.fit`.

    ``fields`` are sorted by frequency (desc) then name. ``coverage_threshold``
    is the ``min_frequency`` used during the fit.
    """

    fields: List[SchemaField]
    n_documents: int
    coverage_threshold: float

    def to_pydantic_model(self, name: str = "DiscoveredModel") -> Type[BaseModel]:
        """Build a Pydantic model whose fields are all optional.

        Type choice is conservative: mixed ``int``/``float`` becomes
        ``Optional[float]``. Mixed scalar/string observations become
        ``Optional[str]``. Nested dicts and lists are typed as ``dict``
        and ``list``; inner keys are not expanded.
        """
        fields_def = {}
        for f in self.fields:
            fields_def[f.name] = (_annotation_from_typenames(f.types), None)
        return create_model(name, **fields_def)  # type: ignore[call-overload]


class SchemaWeaver:
    """Induce a merged schema from sample dicts.

    Parameters
    ----------
    min_frequency:
        Keep a canonical field only if it appears in at least this
        fraction of documents. Default ``0.3``.
    """

    def __init__(self, min_frequency: float = 0.3):
        self.min_frequency = min_frequency

    def fit(self, documents: List[Dict[str, Any]]) -> DiscoveredSchema:
        """Cluster keys, drop rare fields, and return a :class:`DiscoveredSchema`.

        If a single document contains two keys that map to the same
        canonical name (for example ``product_name`` and ``title``), the
        first key in insertion order supplies the stored value. Both raw
        keys are still recorded as aliases.

        Confidence is ``min(1.0, frequency + 0.1 * alias_count)``.
        Up to three non-null example values are kept per field.
        """
        if not documents:
            return DiscoveredSchema(
                fields=[],
                n_documents=0,
                coverage_threshold=self.min_frequency,
            )

        by_field: Dict[str, List[Any]] = defaultdict(list)
        alias_map: Dict[str, set] = defaultdict(set)
        n = len(documents)

        for doc in documents:
            seen_canon = set()
            for raw_k, v in doc.items():
                c = canonical_field(raw_k)
                alias_map[c].add(raw_k)
                if c not in seen_canon:
                    by_field[c].append(v)
                    seen_canon.add(c)

        fields: List[SchemaField] = []
        for name, values in by_field.items():
            freq = len(values) / n
            if freq < self.min_frequency:
                continue
            type_names = sorted({type(v).__name__ for v in values if v is not None}) or [
                "NoneType"
            ]
            conf = min(1.0, freq + 0.1 * len(alias_map[name]))
            fields.append(
                SchemaField(
                    name=name,
                    types=type_names,
                    frequency=round(freq, 3),
                    examples=[v for v in values if v is not None][:3],
                    aliases=sorted(alias_map[name]),
                    confidence=round(conf, 3),
                )
            )

        fields.sort(key=lambda f: (-f.frequency, f.name))
        return DiscoveredSchema(
            fields=fields,
            n_documents=n,
            coverage_threshold=self.min_frequency,
        )

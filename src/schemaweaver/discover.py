"""Infer a merged schema from a list of extracted page dicts."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Type

from pydantic import BaseModel, ConfigDict, Field, create_model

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


def _coerce_document_list(documents: Any) -> List[Any]:
    """Return ``documents`` as a list, or raise a clear TypeError."""
    if documents is None or isinstance(documents, (str, bytes, Mapping)):
        kind = "None" if documents is None else type(documents).__name__
        raise TypeError(
            f"documents must be a sequence of mappings, not {kind}"
        )
    if isinstance(documents, list):
        return documents
    try:
        return list(documents)
    except TypeError as exc:
        raise TypeError("documents must be a sequence of mappings") from exc


def _pydantic_field_name(name: str, taken: set[str]) -> str:
    """Return a field name Pydantic will accept, unique within ``taken``."""
    candidate = "f_model_config" if name == "model_config" else name
    base = candidate
    n = 2
    while candidate in taken:
        candidate = f"{base}_{n}"
        n += 1
    taken.add(candidate)
    return candidate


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
        if not isinstance(name, str):
            raise TypeError(f"name must be a str, got {type(name).__name__}")
        if not name.isidentifier():
            raise ValueError(f"name must be a valid Python identifier, got {name!r}")
        taken: set[str] = set()
        fields_def = {}
        for f in self.fields:
            if not f.name:
                raise ValueError("cannot build a model from a field with an empty name")
            field_name = _pydantic_field_name(f.name, taken)
            fields_def[field_name] = (_annotation_from_typenames(f.types), None)
        return create_model(
            name,
            __config__=ConfigDict(protected_namespaces=()),
            **fields_def,
        )  # type: ignore[call-overload]


class SchemaWeaver:
    """Induce a merged schema from sample dicts.

    Parameters
    ----------
    min_frequency:
        Keep a canonical field only if it appears in at least this
        fraction of documents. Default ``0.3``.
    """

    def __init__(self, min_frequency: float = 0.3):
        if isinstance(min_frequency, bool) or not isinstance(min_frequency, (int, float)):
            raise TypeError(
                f"min_frequency must be a number, got {type(min_frequency).__name__}"
            )
        if not math.isfinite(min_frequency) or min_frequency < 0 or min_frequency > 1:
            raise ValueError("min_frequency must be a finite number in the range [0, 1]")
        self.min_frequency = float(min_frequency)

    def fit(self, documents: List[Dict[str, Any]]) -> DiscoveredSchema:
        """Cluster keys, drop rare fields, and return a :class:`DiscoveredSchema`.

        If a single document contains two keys that map to the same
        canonical name (for example ``product_name`` and ``title``), the
        first key in insertion order supplies the stored value. Both raw
        keys are still recorded as aliases.

        Confidence is ``min(1.0, frequency + 0.1 * alias_count)``.
        Up to three non-null example values are kept per field.

        Keys that normalize to an empty string (punctuation-only, CJK-only,
        and similar) are skipped instead of merging into one blank field.
        """
        docs = _coerce_document_list(documents)
        if not docs:
            return DiscoveredSchema(
                fields=[],
                n_documents=0,
                coverage_threshold=self.min_frequency,
            )

        by_field: Dict[str, List[Any]] = defaultdict(list)
        alias_map: Dict[str, set] = defaultdict(set)
        n = len(docs)

        for i, doc in enumerate(docs):
            if not isinstance(doc, Mapping):
                raise TypeError(
                    f"documents[{i}] must be a mapping, got {type(doc).__name__}"
                )
            seen_canon = set()
            for raw_k, v in doc.items():
                if not isinstance(raw_k, str):
                    raise TypeError(
                        f"documents[{i}] keys must be strings, got {type(raw_k).__name__}"
                    )
                c = canonical_field(raw_k)
                if not c:
                    continue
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

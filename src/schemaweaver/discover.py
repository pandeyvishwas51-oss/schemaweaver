"""Infer a merged schema from a list of extracted page dicts."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Type

from pydantic import BaseModel, Field, create_model

from src.schemaweaver.normalize import canonical_field, merge_keys


def _python_type(values: List[Any]) -> type:
    non_null = [v for v in values if v is not None]
    if not non_null:
        return Optional[str]  # type: ignore
    types = {type(v) for v in non_null}
    if types <= {int}:
        return Optional[int]  # type: ignore
    if types <= {float, int}:
        return Optional[float]  # type: ignore
    if types <= {bool}:
        return Optional[bool]  # type: ignore
    if types <= {list}:
        return Optional[list]  # type: ignore
    if types <= {dict}:
        return Optional[dict]  # type: ignore
    return Optional[str]  # type: ignore


class SchemaField(BaseModel):
    name: str
    types: List[str]
    frequency: float
    examples: List[Any] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    confidence: float


class DiscoveredSchema(BaseModel):
    fields: List[SchemaField]
    n_documents: int
    coverage_threshold: float

    def to_pydantic_model(self, name: str = "DiscoveredModel") -> Type[BaseModel]:
        fields_def = {}
        for f in self.fields:
            # simple optional str default; refine by first type hint
            py = Optional[str]
            if "int" in f.types and "str" not in f.types:
                py = Optional[int]
            elif "float" in f.types:
                py = Optional[float]
            elif "bool" in f.types:
                py = Optional[bool]
            fields_def[f.name] = (py, None)
        return create_model(name, **fields_def)  # type: ignore


class SchemaWeaver:
    def __init__(self, min_frequency: float = 0.3):
        self.min_frequency = min_frequency

    def fit(self, documents: List[Dict[str, Any]]) -> DiscoveredSchema:
        if not documents:
            return DiscoveredSchema(fields=[], n_documents=0, coverage_threshold=self.min_frequency)

        # canonical buckets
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
            type_names = sorted({type(v).__name__ for v in values if v is not None}) or ["NoneType"]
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

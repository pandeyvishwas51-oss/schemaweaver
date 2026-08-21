"""SchemaWeaver: discover merged JSON schemas from unstructured page dicts."""

from .discover import DiscoveredSchema, SchemaField, SchemaWeaver
from .normalize import SYNONYMS, canonical_field, merge_keys, normalize_key

__version__ = "0.1.0"
__all__ = [
    "DiscoveredSchema",
    "SYNONYMS",
    "SchemaField",
    "SchemaWeaver",
    "canonical_field",
    "merge_keys",
    "normalize_key",
    "__version__",
]

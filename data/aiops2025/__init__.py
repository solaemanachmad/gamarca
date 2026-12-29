"""data.aiops2025
==============
AIOps2025 benchmark dataset loader and fault taxonomy.
"""

from data.aiops2025.loader import Release, AIOpsCase

# Taxonomy is optional: telemetry-only consumers must not depend on inference
# ontology modules. Preserve the legacy attributes through lazy loading.
_TAXONOMY_NAMES = {"FINGERPRINTS", "DEFINITIONS", "LEVEL", "RESIDUAL", "FALLBACK", "phrase"}


def __getattr__(name):
    if name in _TAXONOMY_NAMES:
        from data.aiops2025 import taxonomy
        return getattr(taxonomy, name)
    raise AttributeError(name)


__all__ = [
    "Release",
    "AIOpsCase",
    "FINGERPRINTS",
    "DEFINITIONS",
    "LEVEL",
    "RESIDUAL",
    "FALLBACK",
    "phrase",
]

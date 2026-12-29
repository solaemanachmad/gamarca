"""data.rca100
============
RCA100 benchmark dataset loader and fault taxonomy.
"""

from data.rca100.loader import Case, list_case_ids, resolve_entity_by_name, normalize_entity_ids

# Optional inference taxonomy: telemetry readers must work in a minimal payload.
_TAXONOMY_NAMES = {"FAULT_GROUPS", "FAULT_DEFINITIONS", "taxonomy_prompt_block", "fault_group"}


def __getattr__(name):
    if name in _TAXONOMY_NAMES:
        from data.rca100 import taxonomy
        return getattr(taxonomy, name)
    raise AttributeError(name)


__all__ = [
    "Case",
    "list_case_ids",
    "resolve_entity_by_name",
    "normalize_entity_ids",
    "FAULT_GROUPS",
    "FAULT_DEFINITIONS",
    "taxonomy_prompt_block",
    "fault_group",
]

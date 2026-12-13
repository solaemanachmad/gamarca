"""GAMARCA Core v2: additive, switchable, label-free extensions of the frozen core."""

from gama.core_v2.hierarchy import hierarchy_from_case, describe_entity, hierarchy_consistent
from gama.core_v2.joint import joint_candidates
from gama.core_v2.fusion import adaptive_fuse, modality_support
from gama.core_v2.temporal import temporal_adjust

__all__ = [
    "hierarchy_from_case", "describe_entity", "hierarchy_consistent", "joint_candidates",
    "adaptive_fuse", "modality_support", "temporal_adjust",
]

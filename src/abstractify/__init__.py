"""Deterministically rename project-defined Python identifiers to opaque hashes."""

from .hasher import DEFAULT_SEED, AbstractifyError, CollisionError, SeedError, hash_identifier
from .project import apply_project, copy_project, restore_project
from .rewriter import ParseError, abstract_source, abstract_sources

__all__ = [
    "DEFAULT_SEED",
    "AbstractifyError",
    "CollisionError",
    "ParseError",
    "SeedError",
    "abstract_source",
    "abstract_sources",
    "apply_project",
    "copy_project",
    "hash_identifier",
    "restore_project",
]

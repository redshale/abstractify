"""Deterministic keyed BLAKE2b identifier hashing."""

from __future__ import annotations

import hashlib
import re

DEFAULT_SEED = "a1b2c3d4"
_SEED_RE = re.compile(r"^[0-9a-fA-F]{8}$")


class AbstractifyError(Exception):
    """Base error for abstractify failures."""


class SeedError(AbstractifyError):
    """Raised when a seed is not 8 hex characters."""


class CollisionError(AbstractifyError):
    """Raised when two distinct names hash to the same identifier."""


def normalize_seed(seed: str) -> str:
    """Validate and lowercase an 8-hex-character seed."""
    if not isinstance(seed, str) or not _SEED_RE.match(seed):
        raise SeedError(f"seed must be 8 hex characters, got {seed!r}")
    return seed.lower()


def hash_identifier(name: str, seed: str) -> str:
    """Map an identifier name to x_<16 hex>_<8 hex seed>."""
    norm_seed = normalize_seed(seed)
    key = bytes.fromhex(norm_seed)
    digest = hashlib.blake2b(name.encode("utf-8"), key=key, digest_size=8).hexdigest()
    return f"x_{digest}_{norm_seed}"


def build_rename_map(names: set[str], seed: str) -> dict[str, str]:
    """Build original -> hashed identifier map, raising CollisionError on any collision."""
    norm_seed = normalize_seed(seed)
    mapping: dict[str, str] = {}
    reverse: dict[str, str] = {}
    for name in sorted(names):
        hashed = hash_identifier(name, norm_seed)
        if hashed in reverse:
            raise CollisionError(f"hash collision: {reverse[hashed]!r} and {name!r} both map to {hashed!r}")
        mapping[name] = hashed
        reverse[hashed] = name
    return mapping

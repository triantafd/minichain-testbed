"""Consensus: longest-chain rule, chain comparison, and fork resolution."""

from __future__ import annotations

from minichain.app.core.block import Block
from minichain.app.core.blockchain import Blockchain


def validate_chain(chain: Blockchain, *, check_difficulty: bool = True) -> bool:
    """Full validation — delegates to chain.is_valid() with difficulty flag."""
    return chain.is_valid(check_difficulty=check_difficulty)


def is_longer_chain(candidate: Blockchain, current: Blockchain) -> bool:
    """Return True if candidate is strictly longer than current."""
    return len(candidate) > len(current)


def build_chain_from_block_dicts(
    block_dicts: list[dict],
    difficulty: int,
) -> Blockchain | None:
    """Reconstruct a Blockchain from a list of serialised block dicts.

    Returns None if any block dict is malformed.
    """
    required_keys = {"index", "previous_hash", "timestamp", "data", "nonce", "hash"}
    blocks: list[Block] = []
    for bd in block_dicts:
        if not isinstance(bd, dict):
            return None
        if not required_keys.issubset(bd.keys()):
            return None
        blocks.append(Block(
            index=bd["index"],
            previous_hash=bd["previous_hash"],
            timestamp=bd["timestamp"],
            data=bd["data"],
            nonce=bd["nonce"],
            hash=bd["hash"],
        ))

    if not blocks:
        return None

    candidate = Blockchain(difficulty=difficulty)
    candidate._blocks = blocks
    return candidate


def resolve_fork(
    current: Blockchain,
    candidate: Blockchain,
    *,
    check_difficulty: bool = True,
) -> bool:
    """Apply the longest-chain rule to resolve a fork.

    If candidate is longer and valid, replaces current's blocks in-place.
    Returns True if the chain was replaced, False otherwise.
    """
    if not is_longer_chain(candidate, current):
        return False

    if not validate_chain(candidate, check_difficulty=check_difficulty):
        return False

    current._blocks = list(candidate._blocks)
    return True

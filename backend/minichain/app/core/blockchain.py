"""Blockchain: ordered list of blocks with validation."""

from __future__ import annotations

import time

from minichain.app.core.block import Block

GENESIS_PREVIOUS_HASH = "0"


def create_genesis_block(
    data: str = "Genesis Block",
    *,
    timestamp: float | None = None,
) -> Block:
    """First block in every chain; previous hash is a fixed sentinel."""
    ts = time.time() if timestamp is None else timestamp
    return Block.new(index=0, previous_hash=GENESIS_PREVIOUS_HASH, data=data, timestamp=ts)


class Blockchain:
    """In-memory chain starting at genesis."""

    def __init__(self, genesis: Block | None = None) -> None:
        self._blocks: list[Block] = [genesis if genesis is not None else create_genesis_block()]

    @property
    def blocks(self) -> tuple[Block, ...]:
        return tuple(self._blocks)

    def __len__(self) -> int:
        return len(self._blocks)

    def latest_block(self) -> Block:
        return self._blocks[-1]

    def add_block(self, data: str, *, timestamp: float | None = None) -> Block:
        """Append a new block after the current tip."""
        tip = self.latest_block()
        block = Block.new(
            index=tip.index + 1,
            previous_hash=tip.hash,
            data=data,
            timestamp=timestamp,
        )
        self._blocks.append(block)
        return block

    def is_valid(self) -> bool:
        """Validate genesis, hashes, linkage, and indices."""
        if not self._blocks:
            return False

        genesis = self._blocks[0]
        if genesis.index != 0:
            return False
        if genesis.previous_hash != GENESIS_PREVIOUS_HASH:
            return False
        if not genesis.is_hash_valid():
            return False

        for i in range(1, len(self._blocks)):
            prev, cur = self._blocks[i - 1], self._blocks[i]
            if cur.index != prev.index + 1:
                return False
            if cur.previous_hash != prev.hash:
                return False
            if not cur.is_hash_valid():
                return False

        return True

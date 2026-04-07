"""Block model and SHA-256 hashing for MiniChain."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_block_payload(
    index: int,
    previous_hash: str,
    timestamp: float,
    data: str,
) -> str:
    """Deterministic block hash from public fields (hex digest)."""
    payload = f"{index}|{previous_hash}|{timestamp}|{data}"
    return sha256_hex(payload.encode("utf-8"))


@dataclass(frozen=True, slots=True)
class Block:
    """A single block in the chain."""

    index: int
    previous_hash: str
    timestamp: float
    data: str
    hash: str

    @classmethod
    def new(
        cls,
        index: int,
        previous_hash: str,
        data: str,
        *,
        timestamp: float | None = None,
    ) -> Block:
        ts = time.time() if timestamp is None else timestamp
        h = hash_block_payload(index, previous_hash, ts, data)
        return cls(
            index=index,
            previous_hash=previous_hash,
            timestamp=ts,
            data=data,
            hash=h,
        )

    def computed_hash(self) -> str:
        return hash_block_payload(
            self.index, self.previous_hash, self.timestamp, self.data
        )

    def is_hash_valid(self) -> bool:
        return self.hash == self.computed_hash()

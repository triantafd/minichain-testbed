"""Block model and SHA-256 hashing for MiniChain (with PoW nonce)."""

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
    nonce: int,
) -> str:
    """Deterministic block hash from public fields (hex digest)."""
    payload = f"{index}|{previous_hash}|{timestamp}|{data}|{nonce}"
    return sha256_hex(payload.encode("utf-8"))


@dataclass(frozen=True, slots=True)
class Block:
    """A single block in the chain."""

    index: int
    previous_hash: str
    timestamp: float
    data: str
    nonce: int
    hash: str

    @classmethod
    def new(
        cls,
        index: int,
        previous_hash: str,
        data: str,
        *,
        nonce: int = 0,
        timestamp: float | None = None,
    ) -> Block:
        ts = time.time() if timestamp is None else timestamp
        h = hash_block_payload(
            index=index,
            previous_hash=previous_hash,
            timestamp=timestamp if timestamp is not None else ts,
            data=data,
            nonce=nonce,
        )
        return cls(
            index=index,
            previous_hash=previous_hash,
            timestamp=ts,
            data=data,
            nonce=nonce,
            hash=h,
        )

    def computed_hash(self) -> str:
        return hash_block_payload(
            index=self.index,
            previous_hash=self.previous_hash,
            timestamp=self.timestamp,
            data=self.data,
            nonce=self.nonce,
        )

    def is_hash_valid(self) -> bool:
        return self.hash == self.computed_hash()

    def meets_difficulty(self, difficulty: int) -> bool:
        """Check if the hash starts with `difficulty` number of zeros."""
        return self.hash.startswith("0" * difficulty)

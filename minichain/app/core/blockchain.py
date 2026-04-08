"""Blockchain: ordered list of blocks with validation, mining, and balances."""

from __future__ import annotations

import json
import time

from minichain.app.core.block import Block
from minichain.app.core.transaction import Transaction

GENESIS_PREVIOUS_HASH = "0"
MINING_REWARD = 50.0
MINING_SENDER = "NETWORK"    # sentinel for coinbase (reward) transactions


def create_genesis_block(
    data: str = "Genesis Block",
    *,
    timestamp: float | None = None,
) -> Block:
    """First block in every chain; previous hash is a fixed sentinel."""
    ts = time.time() if timestamp is None else timestamp
    return Block.new(index=0, previous_hash=GENESIS_PREVIOUS_HASH, data=data, timestamp=ts)


class Blockchain:
    """In-memory chain with proof-of-work mining and balance tracking."""

    def __init__(
        self,
        difficulty: int = 2,
        genesis: Block | None = None,
    ) -> None:
        self.difficulty = difficulty
        self._blocks: list[Block] = [
            genesis if genesis is not None else create_genesis_block()
        ]

    @property
    def blocks(self) -> tuple[Block, ...]:
        return tuple(self._blocks)

    def __len__(self) -> int:
        return len(self._blocks)

    def latest_block(self) -> Block:
        return self._blocks[-1]

    def add_block(self, data: str, *, timestamp: float | None = None) -> Block:
        """Append a new block (no PoW required — use mine_block for PoW)."""
        tip = self.latest_block()
        block = Block.new(
            index=tip.index + 1,
            previous_hash=tip.hash,
            data=data,
            timestamp=timestamp,
        )
        self._blocks.append(block)
        return block

    def validate_transactions(self, transactions: list[Transaction]) -> tuple[list[Transaction], list[Transaction]]:
        """Split transactions into valid and rejected based on signatures and balances.

        Returns (accepted, rejected).
        """
        accepted: list[Transaction] = []
        rejected: list[Transaction] = []
        pending_debits: dict[str, float] = {}

        for tx in transactions:
            if not tx.is_signature_valid():
                rejected.append(tx)
                continue

            if tx.amount <= 0:
                rejected.append(tx)
                continue

            already_spent = pending_debits.get(tx.sender, 0.0)
            available = self.get_balance(tx.sender) - already_spent
            if tx.amount > available:
                rejected.append(tx)
                continue

            pending_debits[tx.sender] = already_spent + tx.amount
            accepted.append(tx)

        return accepted, rejected

    def mine_block(
        self,
        transactions: list[Transaction],
        miner_address: str,
        *,
        timestamp: float | None = None,
        skip_validation: bool = False,
    ) -> Block:
        """Mine a new block: find a nonce that satisfies the difficulty target.

        A mining-reward transaction is prepended automatically.
        Transactions with invalid signatures or insufficient balance are dropped.
        """
        ts = time.time() if timestamp is None else timestamp
        tip = self.latest_block()
        index = tip.index + 1
        previous_hash = tip.hash

        if skip_validation:
            valid_txs = transactions
        else:
            valid_txs, _ = self.validate_transactions(transactions)

        tx_dicts = [tx.to_dict() for tx in valid_txs]
        reward_dict = {
            "sender": MINING_SENDER,
            "recipient": miner_address,
            "amount": MINING_REWARD,
        }
        all_tx = [reward_dict] + tx_dicts
        data = json.dumps(all_tx, sort_keys=True)

        nonce = 0
        while True:
            block = Block.new(
                index=index,
                previous_hash=previous_hash,
                data=data,
                nonce=nonce,
                timestamp=ts,
            )
            if block.meets_difficulty(self.difficulty):
                break
            nonce += 1

        self._blocks.append(block)
        return block

    def get_balance(self, address: str) -> float:
        """Compute balance by scanning all mined blocks for transactions."""
        balance = 0.0
        for block in self._blocks:
            try:
                txs = json.loads(block.data)
            except (json.JSONDecodeError, TypeError):
                continue
            if not isinstance(txs, list):
                continue
            for tx in txs:
                if not isinstance(tx, dict):
                    continue
                if tx.get("recipient") == address:
                    balance += float(tx.get("amount", 0))
                if tx.get("sender") == address:
                    balance -= float(tx.get("amount", 0))
        return balance

    def is_valid(self, *, check_difficulty: bool = False) -> bool:
        """Validate genesis, hashes, linkage, indices, and optionally difficulty."""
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
            if check_difficulty and not cur.meets_difficulty(self.difficulty):
                return False

        return True

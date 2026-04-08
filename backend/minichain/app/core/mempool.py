"""Mempool: holds unconfirmed transactions until they are mined into a block."""

from __future__ import annotations

from minichain.app.core.transaction import Transaction


class Mempool:
    """In-memory pool of pending (unconfirmed) transactions."""

    def __init__(self) -> None:
        self._pending: list[Transaction] = []

    @property
    def pending(self) -> tuple[Transaction, ...]:
        """Read-only view of pending transactions."""
        return tuple(self._pending)

    def __len__(self) -> int:
        return len(self._pending)

    def add_transaction(self, tx: Transaction) -> bool:
        """Validate and add a transaction to the pool.

        Returns True if accepted, False if rejected.
        """
        if not isinstance(tx, Transaction):
            return False

        if tx.amount <= 0:
            return False

        if not tx.is_signature_valid():
            return False

        if self._is_duplicate(tx):
            return False

        self._pending.append(tx)
        return True

    def get_transactions(self, max_count: int | None = None) -> list[Transaction]:
        """Return pending transactions (up to max_count)."""
        if max_count is None:
            return list(self._pending)
        return list(self._pending[:max_count])

    def clear(self) -> None:
        """Remove all pending transactions (called after mining a block)."""
        self._pending.clear()

    def remove_transactions(self, mined: list[Transaction]) -> None:
        """Remove specific transactions that were included in a mined block."""
        mined_set = {id(tx) for tx in mined}
        self._pending = [tx for tx in self._pending if id(tx) not in mined_set]

    def _is_duplicate(self, tx: Transaction) -> bool:
        """Check if an identical transaction is already pending."""
        for existing in self._pending:
            if (
                existing.sender == tx.sender
                and existing.recipient == tx.recipient
                and existing.amount == tx.amount
                and existing.timestamp == tx.timestamp
            ):
                return True
        return False

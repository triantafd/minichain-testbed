"""PeerManager: tracks known peer nodes in the network."""

from __future__ import annotations


class PeerManager:
    """Maintains a set of peer node URLs."""

    def __init__(self) -> None:
        self._peers: set[str] = set()

    @property
    def peers(self) -> frozenset[str]:
        return frozenset(self._peers)

    def __len__(self) -> int:
        return len(self._peers)

    def register(self, address: str) -> bool:
        """Add a peer address (e.g. 'http://localhost:5001').

        Returns True if new, False if already known.
        """
        normalized = address.rstrip("/")
        if normalized in self._peers:
            return False
        self._peers.add(normalized)
        return True

    def unregister(self, address: str) -> bool:
        normalized = address.rstrip("/")
        if normalized in self._peers:
            self._peers.discard(normalized)
            return True
        return False

    def all(self) -> list[str]:
        return sorted(self._peers)

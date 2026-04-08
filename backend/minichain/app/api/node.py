"""Node: ties together blockchain, mempool, and peers into one logical node."""

from __future__ import annotations

from minichain.app.core.blockchain import Blockchain
from minichain.app.core.mempool import Mempool
from minichain.app.network.peer_manager import PeerManager


class Node:
    """A single blockchain node holding its own chain, mempool, and peer list."""

    def __init__(self, difficulty: int = 2) -> None:
        self.chain = Blockchain(difficulty=difficulty)
        self.mempool = Mempool()
        self.peers = PeerManager()

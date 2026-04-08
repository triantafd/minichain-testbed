"""FastAPI routes for the MiniChain node."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException

from minichain.app.api.node import Node
from minichain.app.api.schemas import (
    BalanceResponse,
    BlockResponse,
    ChainResponse,
    MineRequest,
    MineResponse,
    PeerRegisterRequest,
    PeerResponse,
    SyncResponse,
    TransactionRequest,
    TransactionResponse,
    TransactionSubmitRequest,
)
from minichain.app.core.consensus import build_chain_from_block_dicts, resolve_fork
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet

router = APIRouter()

_node = Node(difficulty=2)


def get_node() -> Node:
    return _node


def set_node(node: Node) -> None:
    global _node
    _node = node


def _block_to_response(block) -> BlockResponse:
    return BlockResponse(
        index=block.index,
        previous_hash=block.previous_hash,
        timestamp=block.timestamp,
        data=block.data,
        nonce=block.nonce,
        hash=block.hash,
    )


# ── GET /chain ────────────────────────────────────────────────────────────

@router.get("/chain", response_model=ChainResponse)
def get_chain():
    """Return the full blockchain."""
    node = get_node()
    blocks = [_block_to_response(b) for b in node.chain.blocks]
    return ChainResponse(chain=blocks, length=len(node.chain))


# ── GET /balance/{address} ────────────────────────────────────────────────

@router.get("/balance/{address}", response_model=BalanceResponse)
def get_balance(address: str):
    """Return the balance of an address."""
    node = get_node()
    balance = node.chain.get_balance(address)
    return BalanceResponse(address=address, balance=balance)


# ── POST /transactions/new ────────────────────────────────────────────────

@router.post("/transactions/new", response_model=TransactionResponse)
def create_transaction(req: TransactionRequest):
    """Sign and submit a new transaction to the mempool."""
    node = get_node()
    try:
        sender_wallet = Wallet.from_private_key_hex(req.sender_private_key_hex)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid sender private key")

    try:
        tx = Transaction.create(
            sender_wallet=sender_wallet,
            recipient_public_key_hex=req.recipient,
            amount=req.amount,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    accepted = node.mempool.add_transaction(tx)
    if not accepted:
        raise HTTPException(status_code=400, detail="Transaction rejected (invalid signature or duplicate)")

    return TransactionResponse(
        message="Transaction added to mempool",
        transaction=tx.to_dict(),
    )


# ── POST /transactions/submit ─────────────────────────────────────────────

@router.post("/transactions/submit", response_model=TransactionResponse)
def submit_transaction(req: TransactionSubmitRequest):
    """Accept a pre-signed transaction (no private key needed)."""
    node = get_node()
    try:
        sig_bytes = bytes.fromhex(req.signature)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid signature hex encoding")

    tx = Transaction(
        sender=req.sender,
        recipient=req.recipient,
        amount=req.amount,
        timestamp=req.timestamp,
        signature=sig_bytes,
    )

    if not tx.is_signature_valid():
        raise HTTPException(status_code=400, detail="Invalid signature")

    accepted = node.mempool.add_transaction(tx)
    if not accepted:
        raise HTTPException(status_code=400, detail="Transaction rejected (duplicate or invalid)")

    return TransactionResponse(
        message="Transaction added to mempool",
        transaction=tx.to_dict(),
    )


# ── GET /transactions/pending ─────────────────────────────────────────────

@router.get("/transactions/pending")
def get_pending_transactions():
    """Return all pending transactions in the mempool."""
    node = get_node()
    return {
        "pending": [tx.to_dict() for tx in node.mempool.pending],
        "count": len(node.mempool),
    }


# ── POST /mine ─────────────────────────────────────────────────────────────

@router.post("/mine", response_model=MineResponse)
def mine(req: MineRequest):
    """Mine a new block with all pending transactions."""
    node = get_node()
    txs = node.mempool.get_transactions()
    block = node.chain.mine_block(
        transactions=txs,
        miner_address=req.miner_address,
    )
    node.mempool.clear()

    return MineResponse(
        message=f"Block {block.index} mined successfully",
        block=_block_to_response(block),
    )


# ── POST /peers/register ──────────────────────────────────────────────────

@router.post("/peers/register", response_model=PeerResponse)
def register_peer(req: PeerRegisterRequest):
    """Register a new peer node."""
    node = get_node()
    is_new = node.peers.register(req.peer_address)
    msg = "Peer registered" if is_new else "Peer already known"
    return PeerResponse(message=msg, peers=node.peers.all())


# ── GET /peers ─────────────────────────────────────────────────────────────

@router.get("/peers", response_model=PeerResponse)
def get_peers():
    """List all known peers."""
    node = get_node()
    return PeerResponse(message="Peer list", peers=node.peers.all())


# ── POST /sync ─────────────────────────────────────────────────────────────

@router.post("/sync", response_model=SyncResponse)
def sync_chain():
    """Query all peers and adopt the longest valid chain."""
    node = get_node()
    current_len = len(node.chain)
    longest_chain_data = None
    longest_len = current_len

    for peer in node.peers.all():
        try:
            resp = httpx.get(f"{peer}/chain", timeout=5.0)
            if resp.status_code != 200:
                continue
            peer_data = resp.json()
            peer_len = peer_data.get("length", 0)
            if peer_len > longest_len:
                longest_len = peer_len
                longest_chain_data = peer_data["chain"]
        except (httpx.RequestError, KeyError):
            continue

    if longest_chain_data is not None:
        candidate = build_chain_from_block_dicts(
            block_dicts=longest_chain_data,
            difficulty=node.chain.difficulty,
        )
        if candidate is not None and resolve_fork(current=node.chain, candidate=candidate):
            return SyncResponse(
                message=f"Chain replaced with longer chain ({longest_len} blocks)",
                chain_length=longest_len,
            )

    return SyncResponse(
        message="Chain is already up to date",
        chain_length=current_len,
    )

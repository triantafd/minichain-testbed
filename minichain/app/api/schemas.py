"""Pydantic models for API request / response bodies."""

from __future__ import annotations

from pydantic import BaseModel, Field


# ── Requests ──────────────────────────────────────────────────────────────

class TransactionRequest(BaseModel):
    sender_private_key_hex: str = Field(..., description="Hex-encoded private key of the sender")
    recipient: str = Field(..., description="Public key hex of the recipient")
    amount: float = Field(..., gt=0, description="Amount to transfer (must be positive)")


class TransactionSubmitRequest(BaseModel):
    sender: str = Field(..., description="Public key hex of the sender")
    recipient: str = Field(..., description="Public key hex of the recipient")
    amount: float = Field(..., gt=0, description="Amount to transfer (must be positive)")
    timestamp: float = Field(..., description="Unix timestamp of the transaction")
    signature: str = Field(..., description="Hex-encoded ECDSA signature")


class PeerRegisterRequest(BaseModel):
    peer_address: str = Field(..., description="URL of the peer node, e.g. http://localhost:5001")


class MineRequest(BaseModel):
    miner_address: str = Field(..., description="Public key hex of the miner (receives the reward)")


# ── Responses ─────────────────────────────────────────────────────────────

class BlockResponse(BaseModel):
    index: int
    previous_hash: str
    timestamp: float
    data: str
    nonce: int
    hash: str


class ChainResponse(BaseModel):
    chain: list[BlockResponse]
    length: int


class BalanceResponse(BaseModel):
    address: str
    balance: float


class TransactionResponse(BaseModel):
    message: str
    transaction: dict


class MineResponse(BaseModel):
    message: str
    block: BlockResponse


class PeerResponse(BaseModel):
    message: str
    peers: list[str]


class SyncResponse(BaseModel):
    message: str
    chain_length: int

"""Transaction: signed transfer of value between wallets."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from minichain.app.core.wallet import Wallet


def _tx_payload(
    sender: str,
    recipient: str,
    amount: float,
    timestamp: float,
) -> bytes:
    """Canonical byte representation used for signing and verification."""
    obj = {
        "sender": sender,
        "recipient": recipient,
        "amount": amount,
        "timestamp": timestamp,
    }
    return json.dumps(obj, sort_keys=True).encode("utf-8")


@dataclass(frozen=True, slots=True)
class Transaction:
    """A value transfer signed by the sender's private key."""

    sender: str          # public key hex of sender
    recipient: str       # public key hex of recipient
    amount: float
    timestamp: float
    signature: bytes

    @classmethod
    def create(
        cls,
        sender_wallet: Wallet,
        recipient_public_key_hex: str,
        amount: float,
        *,
        timestamp: float | None = None,
    ) -> Transaction:
        """Build and sign a new transaction."""
        if amount <= 0:
            raise ValueError("Transaction amount must be positive")

        ts = time.time() if timestamp is None else timestamp
        sender_hex = sender_wallet.public_key_hex()
        payload = _tx_payload(
            sender=sender_hex,
            recipient=recipient_public_key_hex,
            amount=amount,
            timestamp=ts,
        )
        sig = sender_wallet.sign(payload)
        return cls(
            sender=sender_hex,
            recipient=recipient_public_key_hex,
            amount=amount,
            timestamp=ts,
            signature=sig,
        )

    def payload_bytes(self) -> bytes:
        """Recompute the canonical payload (for verification)."""
        return _tx_payload(
            sender=self.sender,
            recipient=self.recipient,
            amount=self.amount,
            timestamp=self.timestamp,
        )

    def is_signature_valid(self) -> bool:
        """Verify the signature matches sender + payload."""
        return Wallet.verify(
            public_key_hex=self.sender,
            message=self.payload_bytes(),
            signature=self.signature,
        )

    def to_dict(self) -> dict:
        """Serialisable representation (signature as hex)."""
        return {
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "timestamp": self.timestamp,
            "signature": self.signature.hex(),
        }

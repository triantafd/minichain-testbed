"""Tests for Week 2: Wallets + Transactions + signature verification."""

from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet

import pytest


# ---------------------------------------------------------------------------
# Wallet tests
# ---------------------------------------------------------------------------

def test_wallet_create_generates_keypair():
    w = Wallet.create()
    assert len(w.public_key_hex()) == 128   # uncompressed SECP256k1 pubkey = 64 bytes = 128 hex chars
    assert len(w.private_key_hex()) == 64   # 32 bytes = 64 hex chars


def test_wallet_restore_from_private_key_hex():
    w1 = Wallet.create()
    w2 = Wallet.from_private_key_hex(w1.private_key_hex())
    assert w1.public_key_hex() == w2.public_key_hex()


def test_wallet_sign_and_verify():
    w = Wallet.create()
    message = b"hello blockchain"
    sig = w.sign(message)
    assert Wallet.verify(
        public_key_hex=w.public_key_hex(),
        message=message,
        signature=sig,
    )


def test_wallet_verify_rejects_wrong_message():
    w = Wallet.create()
    sig = w.sign(b"original")
    assert not Wallet.verify(
        public_key_hex=w.public_key_hex(),
        message=b"tampered",
        signature=sig,
    )


def test_wallet_verify_rejects_wrong_key():
    w1 = Wallet.create()
    w2 = Wallet.create()
    sig = w1.sign(b"data")
    assert not Wallet.verify(
        public_key_hex=w2.public_key_hex(),
        message=b"data",
        signature=sig,
    )


# ---------------------------------------------------------------------------
# Transaction tests
# ---------------------------------------------------------------------------

def test_create_valid_transaction():
    alice = Wallet.create()
    bob = Wallet.create()
    tx = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=5.0,
        timestamp=100.0,
    )
    assert tx.sender == alice.public_key_hex()
    assert tx.recipient == bob.public_key_hex()
    assert tx.amount == 5.0
    assert tx.timestamp == 100.0
    assert tx.is_signature_valid()


def test_transaction_rejects_zero_amount():
    alice = Wallet.create()
    bob = Wallet.create()
    with pytest.raises(ValueError, match="positive"):
        Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=0,
        )


def test_transaction_rejects_negative_amount():
    alice = Wallet.create()
    bob = Wallet.create()
    with pytest.raises(ValueError, match="positive"):
        Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=-3.0,
        )


def test_tampered_transaction_fails_signature():
    """Simulate attacker changing the amount after signing."""
    alice = Wallet.create()
    bob = Wallet.create()
    tx = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=10.0,
        timestamp=200.0,
    )
    tampered = Transaction(
        sender=tx.sender,
        recipient=tx.recipient,
        amount=999.0,         # attacker changed the amount
        timestamp=tx.timestamp,
        signature=tx.signature,  # signature is from the original amount
    )
    assert not tampered.is_signature_valid()


def test_forged_sender_fails_signature():
    """Attacker signs with their own key but claims to be someone else."""
    alice = Wallet.create()
    bob = Wallet.create()
    attacker = Wallet.create()

    tx = Transaction.create(
        sender_wallet=attacker,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=50.0,
        timestamp=300.0,
    )
    forged = Transaction(
        sender=alice.public_key_hex(),   # claims to be Alice
        recipient=tx.recipient,
        amount=tx.amount,
        timestamp=tx.timestamp,
        signature=tx.signature,          # but signed by attacker
    )
    assert not forged.is_signature_valid()


def test_transaction_to_dict():
    alice = Wallet.create()
    bob = Wallet.create()
    tx = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=1.0,
        timestamp=400.0,
    )
    d = tx.to_dict()
    assert d["sender"] == alice.public_key_hex()
    assert d["recipient"] == bob.public_key_hex()
    assert d["amount"] == 1.0
    assert isinstance(d["signature"], str)  # hex string

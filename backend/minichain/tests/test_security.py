"""Week 6 — Security / attack tests.

Covers:
  - Forged / invalid signatures
  - Double-spend prevention (mempool + mining level)
  - Insufficient balance rejection
  - Malicious block injection
  - Replay attacks (duplicate tx)
  - API-level attacks via /transactions/submit and /transactions/new
  - Negative / zero amount rejection
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from minichain.app.api.main import create_app
from minichain.app.api.node import Node
from minichain.app.api.routes import set_node
from minichain.app.core.block import Block
from minichain.app.core.blockchain import Blockchain, MINING_REWARD, MINING_SENDER
from minichain.app.core.mempool import Mempool
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet


# ── helpers ───────────────────────────────────────────────────────────────

def _fund_wallet(chain: Blockchain, wallet: Wallet, amount: float) -> None:
    """Mine enough blocks so *wallet* has at least *amount* coins."""
    while chain.get_balance(wallet.public_key_hex()) < amount:
        chain.mine_block(
            transactions=[],
            miner_address=wallet.public_key_hex(),
        )


def _make_app(difficulty: int = 1) -> tuple[TestClient, Node]:
    node = Node(difficulty=difficulty)
    set_node(node)
    app = create_app()
    return TestClient(app), node


# ══════════════════════════════════════════════════════════════════════════
# 1. FORGED / INVALID SIGNATURES
# ══════════════════════════════════════════════════════════════════════════

class TestForgedSignatures:
    """Transactions with tampered or fabricated signatures must be rejected."""

    def test_forged_signature_rejected_by_mempool(self):
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        forged = Transaction(
            sender=tx.sender,
            recipient=tx.recipient,
            amount=tx.amount,
            timestamp=tx.timestamp,
            signature=b"\x00" * len(tx.signature),
        )
        pool = Mempool()
        assert not pool.add_transaction(forged)
        assert len(pool) == 0

    def test_wrong_key_signature_rejected(self):
        """Sign with one key, claim to be a different sender."""
        alice = Wallet.create()
        bob = Wallet.create()
        eve = Wallet.create()

        tx = Transaction.create(
            sender_wallet=eve,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        impersonation = Transaction(
            sender=alice.public_key_hex(),
            recipient=tx.recipient,
            amount=tx.amount,
            timestamp=tx.timestamp,
            signature=tx.signature,
        )
        assert not impersonation.is_signature_valid()
        pool = Mempool()
        assert not pool.add_transaction(impersonation)

    def test_tampered_amount_invalidates_signature(self):
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        tampered = Transaction(
            sender=tx.sender,
            recipient=tx.recipient,
            amount=999.0,
            timestamp=tx.timestamp,
            signature=tx.signature,
        )
        assert not tampered.is_signature_valid()

    def test_tampered_recipient_invalidates_signature(self):
        alice = Wallet.create()
        bob = Wallet.create()
        eve = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        tampered = Transaction(
            sender=tx.sender,
            recipient=eve.public_key_hex(),
            amount=tx.amount,
            timestamp=tx.timestamp,
            signature=tx.signature,
        )
        assert not tampered.is_signature_valid()


# ══════════════════════════════════════════════════════════════════════════
# 2. DOUBLE-SPEND PREVENTION
# ══════════════════════════════════════════════════════════════════════════

class TestDoubleSpend:
    """The same funds must not be spendable twice."""

    def test_double_spend_rejected_at_mining(self):
        """Alice has 50, sends 50 twice — second tx should be dropped."""
        chain = Blockchain(difficulty=1)
        alice = Wallet.create()
        bob = Wallet.create()

        _fund_wallet(chain, alice, 50.0)
        assert chain.get_balance(alice.public_key_hex()) == MINING_REWARD

        tx1 = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=50.0,
            timestamp=2000.0,
        )
        tx2 = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=50.0,
            timestamp=2001.0,
        )
        accepted, rejected = chain.validate_transactions([tx1, tx2])
        assert len(accepted) == 1
        assert len(rejected) == 1
        assert tx1 in accepted
        assert tx2 in rejected

    def test_overspend_single_tx_rejected(self):
        """Alice has 50, tries to send 100."""
        chain = Blockchain(difficulty=1)
        alice = Wallet.create()
        bob = Wallet.create()

        _fund_wallet(chain, alice, 50.0)
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=100.0,
            timestamp=3000.0,
        )
        accepted, rejected = chain.validate_transactions([tx])
        assert len(accepted) == 0
        assert tx in rejected

    def test_duplicate_tx_rejected_in_mempool(self):
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        pool = Mempool()
        assert pool.add_transaction(tx)
        assert not pool.add_transaction(tx)
        assert len(pool) == 1

    def test_multiple_valid_spends_within_balance(self):
        """Alice has 100 (2 mining rewards), sends 40 + 40 — both should pass."""
        chain = Blockchain(difficulty=1)
        alice = Wallet.create()
        bob = Wallet.create()

        _fund_wallet(chain, alice, 100.0)

        tx1 = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=40.0,
            timestamp=4000.0,
        )
        tx2 = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=40.0,
            timestamp=4001.0,
        )
        accepted, rejected = chain.validate_transactions([tx1, tx2])
        assert len(accepted) == 2
        assert len(rejected) == 0


# ══════════════════════════════════════════════════════════════════════════
# 3. NEGATIVE / ZERO AMOUNT REJECTION
# ══════════════════════════════════════════════════════════════════════════

class TestBadAmounts:

    def test_zero_amount_rejected_by_create(self):
        alice = Wallet.create()
        bob = Wallet.create()
        with pytest.raises(ValueError, match="positive"):
            Transaction.create(
                sender_wallet=alice,
                recipient_public_key_hex=bob.public_key_hex(),
                amount=0,
            )

    def test_negative_amount_rejected_by_create(self):
        alice = Wallet.create()
        bob = Wallet.create()
        with pytest.raises(ValueError, match="positive"):
            Transaction.create(
                sender_wallet=alice,
                recipient_public_key_hex=bob.public_key_hex(),
                amount=-10,
            )

    def test_negative_amount_rejected_by_mempool(self):
        """Manually craft a tx with negative amount — mempool should reject."""
        alice = Wallet.create()
        bob = Wallet.create()
        payload = b"fake"
        sig = alice.sign(payload)
        bad_tx = Transaction(
            sender=alice.public_key_hex(),
            recipient=bob.public_key_hex(),
            amount=-5.0,
            timestamp=1000.0,
            signature=sig,
        )
        pool = Mempool()
        assert not pool.add_transaction(bad_tx)


# ══════════════════════════════════════════════════════════════════════════
# 4. MALICIOUS BLOCK INJECTION
# ══════════════════════════════════════════════════════════════════════════

class TestMaliciousBlocks:

    def test_block_with_tampered_data_fails_validation(self):
        chain = Blockchain(difficulty=1)
        chain.mine_block(transactions=[], miner_address="miner1")

        tampered_block = Block(
            index=chain.latest_block().index,
            previous_hash=chain.latest_block().previous_hash,
            timestamp=chain.latest_block().timestamp,
            data="TAMPERED DATA — I gave myself 1 million coins",
            nonce=chain.latest_block().nonce,
            hash=chain.latest_block().hash,
        )
        chain._blocks[-1] = tampered_block
        assert not chain.is_valid()

    def test_block_with_wrong_previous_hash_fails(self):
        chain = Blockchain(difficulty=1)
        chain.mine_block(transactions=[], miner_address="miner1")
        chain.mine_block(transactions=[], miner_address="miner1")

        bad_block = Block(
            index=chain.latest_block().index,
            previous_hash="0000deadbeef",
            timestamp=chain.latest_block().timestamp,
            data=chain.latest_block().data,
            nonce=chain.latest_block().nonce,
            hash=chain.latest_block().hash,
        )
        chain._blocks[-1] = bad_block
        assert not chain.is_valid()

    def test_inserted_block_breaks_chain(self):
        """Insert a fake block in the middle of the chain."""
        chain = Blockchain(difficulty=1)
        chain.mine_block(transactions=[], miner_address="m")
        chain.mine_block(transactions=[], miner_address="m")

        fake = Block.new(
            index=1,
            previous_hash=chain._blocks[0].hash,
            data="fake block",
            nonce=0,
            timestamp=9999.0,
        )
        chain._blocks.insert(1, fake)
        assert not chain.is_valid()


# ══════════════════════════════════════════════════════════════════════════
# 5. API-LEVEL SECURITY TESTS
# ══════════════════════════════════════════════════════════════════════════

class TestAPISecurity:

    def test_submit_forged_signature_rejected(self):
        client, node = _make_app()
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        resp = client.post("/transactions/submit", json={
            "sender": tx.sender,
            "recipient": tx.recipient,
            "amount": tx.amount,
            "timestamp": tx.timestamp,
            "signature": "00" * len(tx.signature),
        })
        assert resp.status_code == 400
        assert "Invalid signature" in resp.json()["detail"]

    def test_submit_bad_hex_signature_rejected(self):
        client, node = _make_app()
        resp = client.post("/transactions/submit", json={
            "sender": "aabb",
            "recipient": "ccdd",
            "amount": 5.0,
            "timestamp": 1000.0,
            "signature": "not-valid-hex!!!",
        })
        assert resp.status_code == 400
        assert "hex" in resp.json()["detail"].lower()

    def test_submit_valid_presigned_tx_accepted(self):
        client, node = _make_app()
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        resp = client.post("/transactions/submit", json={
            "sender": tx.sender,
            "recipient": tx.recipient,
            "amount": tx.amount,
            "timestamp": tx.timestamp,
            "signature": tx.signature.hex(),
        })
        assert resp.status_code == 200
        assert "mempool" in resp.json()["message"].lower()

    def test_create_tx_with_invalid_private_key(self):
        client, node = _make_app()
        resp = client.post("/transactions/new", json={
            "sender_private_key_hex": "not_a_valid_key",
            "recipient": "aabb",
            "amount": 5.0,
        })
        assert resp.status_code == 400

    def test_double_submit_rejected(self):
        client, node = _make_app()
        alice = Wallet.create()
        bob = Wallet.create()
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=5.0,
            timestamp=1000.0,
        )
        payload = {
            "sender": tx.sender,
            "recipient": tx.recipient,
            "amount": tx.amount,
            "timestamp": tx.timestamp,
            "signature": tx.signature.hex(),
        }
        resp1 = client.post("/transactions/submit", json=payload)
        assert resp1.status_code == 200
        resp2 = client.post("/transactions/submit", json=payload)
        assert resp2.status_code == 400

    def test_mine_drops_overspend_tx(self):
        """Submit a tx for more than sender owns; mining should drop it."""
        client, node = _make_app()
        alice = Wallet.create()
        bob = Wallet.create()

        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=999.0,
            timestamp=5000.0,
        )
        node.mempool.add_transaction(tx)
        assert len(node.mempool) == 1

        resp = client.post("/mine", json={"miner_address": bob.public_key_hex()})
        assert resp.status_code == 200

        assert node.chain.get_balance(bob.public_key_hex()) == MINING_REWARD
        assert node.chain.get_balance(alice.public_key_hex()) == 0.0


# ══════════════════════════════════════════════════════════════════════════
# 6. REPLAY ATTACK
# ══════════════════════════════════════════════════════════════════════════

class TestReplayAttack:
    """A valid tx that was already mined should not be re-mineable if re-submitted."""

    def test_replay_tx_overspends_and_is_rejected(self):
        chain = Blockchain(difficulty=1)
        alice = Wallet.create()
        bob = Wallet.create()
        miner = Wallet.create()

        _fund_wallet(chain, alice, MINING_REWARD)

        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=MINING_REWARD,
            timestamp=6000.0,
        )
        chain.mine_block(
            transactions=[tx],
            miner_address=miner.public_key_hex(),
        )
        assert chain.get_balance(alice.public_key_hex()) == 0.0

        accepted, rejected = chain.validate_transactions([tx])
        assert len(accepted) == 0
        assert tx in rejected
        assert chain.get_balance(alice.public_key_hex()) == 0.0

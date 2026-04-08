"""Tests for Week 3: Mempool, Proof-of-Work mining, rewards, and balances."""

import json

from minichain.app.core.block import Block, hash_block_payload
from minichain.app.core.blockchain import (
    MINING_REWARD,
    MINING_SENDER,
    Blockchain,
)
from minichain.app.core.mempool import Mempool
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet


# ---------------------------------------------------------------------------
# Block PoW tests
# ---------------------------------------------------------------------------


def test_block_nonce_changes_hash():
    h1 = hash_block_payload(index=1, previous_hash="a", timestamp=1.0, data="d", nonce=0)
    h2 = hash_block_payload(index=1, previous_hash="a", timestamp=1.0, data="d", nonce=1)
    assert h1 != h2


def test_block_meets_difficulty():
    block = Block.new(index=0, previous_hash="0", data="test", nonce=0, timestamp=1.0)
    assert block.meets_difficulty(0)


# ---------------------------------------------------------------------------
# Mempool tests
# ---------------------------------------------------------------------------


def _make_tx(sender_wallet: Wallet, recipient_wallet: Wallet, amount: float) -> Transaction:
    return Transaction.create(
        sender_wallet=sender_wallet,
        recipient_public_key_hex=recipient_wallet.public_key_hex(),
        amount=amount,
        timestamp=1.0,
    )


def test_mempool_add_valid_transaction():
    alice = Wallet.create()
    bob = Wallet.create()
    tx = _make_tx(alice, bob, 5.0)

    pool = Mempool()
    assert pool.add_transaction(tx) is True
    assert len(pool) == 1


def test_mempool_rejects_invalid_signature():
    alice = Wallet.create()
    bob = Wallet.create()
    tx = _make_tx(alice, bob, 5.0)

    tampered = Transaction(
        sender=tx.sender,
        recipient=tx.recipient,
        amount=999.0,
        timestamp=tx.timestamp,
        signature=tx.signature,
    )
    pool = Mempool()
    assert pool.add_transaction(tampered) is False
    assert len(pool) == 0


def test_mempool_rejects_duplicate():
    alice = Wallet.create()
    bob = Wallet.create()
    tx = _make_tx(alice, bob, 5.0)

    pool = Mempool()
    pool.add_transaction(tx)
    assert pool.add_transaction(tx) is False
    assert len(pool) == 1


def test_mempool_clear():
    alice = Wallet.create()
    bob = Wallet.create()
    pool = Mempool()
    pool.add_transaction(_make_tx(alice, bob, 1.0))
    pool.add_transaction(_make_tx(alice, bob, 2.0))
    assert len(pool) == 2
    pool.clear()
    assert len(pool) == 0


def test_mempool_get_transactions_with_limit():
    alice = Wallet.create()
    bob = Wallet.create()
    pool = Mempool()
    for i in range(5):
        tx = Transaction.create(
            sender_wallet=alice,
            recipient_public_key_hex=bob.public_key_hex(),
            amount=float(i + 1),
            timestamp=float(i),
        )
        pool.add_transaction(tx)
    assert len(pool.get_transactions(max_count=3)) == 3
    assert len(pool.get_transactions()) == 5


def test_mempool_remove_transactions():
    alice = Wallet.create()
    bob = Wallet.create()
    tx1 = _make_tx(alice, bob, 1.0)
    tx2 = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=2.0,
        timestamp=2.0,
    )
    pool = Mempool()
    pool.add_transaction(tx1)
    pool.add_transaction(tx2)
    pool.remove_transactions([tx1])
    assert len(pool) == 1
    assert pool.pending[0].amount == 2.0


# ---------------------------------------------------------------------------
# Mining tests
# ---------------------------------------------------------------------------


def test_mine_block_finds_valid_nonce():
    chain = Blockchain(difficulty=2)
    alice = Wallet.create()
    bob = Wallet.create()
    tx = _make_tx(alice, bob, 5.0)

    block = chain.mine_block(
        transactions=[tx],
        miner_address=alice.public_key_hex(),
        timestamp=100.0,
    )
    assert block.meets_difficulty(2)
    assert block.is_hash_valid()
    assert chain.is_valid()


def test_mine_block_includes_reward():
    chain = Blockchain(difficulty=1)
    alice = Wallet.create()
    bob = Wallet.create()
    tx = _make_tx(alice, bob, 10.0)

    block = chain.mine_block(
        transactions=[tx],
        miner_address=alice.public_key_hex(),
        timestamp=200.0,
    )
    txs_in_block = json.loads(block.data)
    reward_tx = txs_in_block[0]
    assert reward_tx["sender"] == MINING_SENDER
    assert reward_tx["recipient"] == alice.public_key_hex()
    assert reward_tx["amount"] == MINING_REWARD


def test_mine_empty_block():
    chain = Blockchain(difficulty=1)
    miner = Wallet.create()
    block = chain.mine_block(
        transactions=[],
        miner_address=miner.public_key_hex(),
        timestamp=300.0,
    )
    assert block.meets_difficulty(1)
    assert chain.is_valid()
    txs = json.loads(block.data)
    assert len(txs) == 1  # only the reward


# ---------------------------------------------------------------------------
# Balance tests
# ---------------------------------------------------------------------------


def test_miner_gets_reward_balance():
    chain = Blockchain(difficulty=1)
    miner = Wallet.create()
    chain.mine_block(
        transactions=[],
        miner_address=miner.public_key_hex(),
        timestamp=1.0,
    )
    assert chain.get_balance(miner.public_key_hex()) == MINING_REWARD


def test_balance_after_transfer():
    chain = Blockchain(difficulty=1)
    alice = Wallet.create()
    bob = Wallet.create()

    chain.mine_block(
        transactions=[],
        miner_address=alice.public_key_hex(),
        timestamp=1.0,
    )
    assert chain.get_balance(alice.public_key_hex()) == MINING_REWARD

    tx = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=10.0,
        timestamp=2.0,
    )
    chain.mine_block(
        transactions=[tx],
        miner_address=alice.public_key_hex(),
        timestamp=3.0,
    )
    assert chain.get_balance(alice.public_key_hex()) == MINING_REWARD * 2 - 10.0
    assert chain.get_balance(bob.public_key_hex()) == 10.0


def test_difficulty_zero_mines_instantly():
    chain = Blockchain(difficulty=0)
    miner = Wallet.create()
    block = chain.mine_block(
        transactions=[],
        miner_address=miner.public_key_hex(),
        timestamp=1.0,
    )
    assert block.nonce == 0
    assert chain.is_valid()

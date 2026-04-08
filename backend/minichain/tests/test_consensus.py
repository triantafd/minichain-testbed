"""Tests for Week 5: Consensus — longest-chain rule, fork simulation, chain validation."""

from minichain.app.core.block import Block
from minichain.app.core.blockchain import Blockchain, MINING_REWARD
from minichain.app.core.consensus import (
    build_chain_from_block_dicts,
    is_longer_chain,
    resolve_fork,
    validate_chain,
)
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet


def _mine_n_blocks(chain: Blockchain, n: int, miner_address: str = "miner") -> None:
    """Helper: mine n empty blocks on the given chain."""
    for i in range(n):
        chain.mine_block(
            transactions=[],
            miner_address=miner_address,
            timestamp=float(100 + i),
        )


# ---------------------------------------------------------------------------
# validate_chain tests
# ---------------------------------------------------------------------------


def test_validate_fresh_chain():
    chain = Blockchain(difficulty=1)
    assert validate_chain(chain, check_difficulty=False)


def test_validate_chain_with_mined_blocks():
    chain = Blockchain(difficulty=1)
    _mine_n_blocks(chain, 3)
    assert validate_chain(chain, check_difficulty=True)


def test_validate_rejects_tampered_block():
    chain = Blockchain(difficulty=1)
    _mine_n_blocks(chain, 2)
    bad = chain._blocks[-1]
    chain._blocks[-1] = Block(
        index=bad.index,
        previous_hash=bad.previous_hash,
        timestamp=bad.timestamp,
        data="tampered data",
        nonce=bad.nonce,
        hash=bad.hash,
    )
    assert not validate_chain(chain)


def test_validate_rejects_broken_link():
    chain = Blockchain(difficulty=1)
    _mine_n_blocks(chain, 2)
    orphan = Block.new(
        index=chain.latest_block().index + 1,
        previous_hash="wrong_hash",
        data="orphan",
        timestamp=999.0,
    )
    chain._blocks.append(orphan)
    assert not validate_chain(chain, check_difficulty=False)


def test_validate_rejects_wrong_difficulty():
    """A block that doesn't meet the difficulty target should be rejected."""
    chain = Blockchain(difficulty=4)
    chain._blocks.append(Block.new(
        index=1,
        previous_hash=chain.latest_block().hash,
        data="easy block",
        nonce=0,
        timestamp=1.0,
    ))
    assert not validate_chain(chain, check_difficulty=True)


def test_validate_skips_difficulty_check_when_disabled():
    chain = Blockchain(difficulty=4)
    chain._blocks.append(Block.new(
        index=1,
        previous_hash=chain.latest_block().hash,
        data="easy block",
        nonce=0,
        timestamp=1.0,
    ))
    assert validate_chain(chain, check_difficulty=False)


# ---------------------------------------------------------------------------
# is_longer_chain tests
# ---------------------------------------------------------------------------


def test_longer_chain_detected():
    short = Blockchain(difficulty=1)
    long = Blockchain(difficulty=1)
    _mine_n_blocks(long, 3)
    assert is_longer_chain(candidate=long, current=short)
    assert not is_longer_chain(candidate=short, current=long)


def test_same_length_not_longer():
    a = Blockchain(difficulty=1)
    b = Blockchain(difficulty=1)
    _mine_n_blocks(a, 2)
    _mine_n_blocks(b, 2)
    assert not is_longer_chain(candidate=a, current=b)


# ---------------------------------------------------------------------------
# build_chain_from_block_dicts tests
# ---------------------------------------------------------------------------


def test_build_chain_from_valid_dicts():
    original = Blockchain(difficulty=1)
    _mine_n_blocks(original, 3)

    dicts = [
        {
            "index": b.index,
            "previous_hash": b.previous_hash,
            "timestamp": b.timestamp,
            "data": b.data,
            "nonce": b.nonce,
            "hash": b.hash,
        }
        for b in original.blocks
    ]
    rebuilt = build_chain_from_block_dicts(dicts, difficulty=1)
    assert rebuilt is not None
    assert len(rebuilt) == len(original)
    assert validate_chain(rebuilt, check_difficulty=True)


def test_build_chain_rejects_malformed_dict():
    result = build_chain_from_block_dicts([{"index": 0}], difficulty=1)
    assert result is None


def test_build_chain_rejects_empty_list():
    result = build_chain_from_block_dicts([], difficulty=1)
    assert result is None


def test_build_chain_rejects_non_dict_entries():
    result = build_chain_from_block_dicts(["not a dict"], difficulty=1)
    assert result is None


# ---------------------------------------------------------------------------
# resolve_fork — the core of consensus
# ---------------------------------------------------------------------------


def test_resolve_fork_adopts_longer_valid_chain():
    """Simulate: node A has 1 block, node B mined 5. A should adopt B's chain."""
    node_a = Blockchain(difficulty=1)
    node_b = Blockchain(difficulty=1)
    _mine_n_blocks(node_b, 5)

    assert len(node_a) == 1
    assert len(node_b) == 6

    replaced = resolve_fork(current=node_a, candidate=node_b)
    assert replaced is True
    assert len(node_a) == 6


def test_resolve_fork_rejects_shorter_chain():
    """A shorter chain should never replace the current chain."""
    long = Blockchain(difficulty=1)
    short = Blockchain(difficulty=1)
    _mine_n_blocks(long, 5)
    _mine_n_blocks(short, 2)

    replaced = resolve_fork(current=long, candidate=short)
    assert replaced is False
    assert len(long) == 6


def test_resolve_fork_rejects_same_length():
    """Equal-length chains: current chain wins (no replacement)."""
    a = Blockchain(difficulty=1)
    b = Blockchain(difficulty=1)
    _mine_n_blocks(a, 3)
    _mine_n_blocks(b, 3)

    replaced = resolve_fork(current=a, candidate=b)
    assert replaced is False


def test_resolve_fork_rejects_invalid_longer_chain():
    """A longer chain with tampered data should be rejected."""
    current = Blockchain(difficulty=1)
    _mine_n_blocks(current, 2)

    fake = Blockchain(difficulty=1)
    _mine_n_blocks(fake, 5)
    bad = fake._blocks[-1]
    fake._blocks[-1] = Block(
        index=bad.index,
        previous_hash=bad.previous_hash,
        timestamp=bad.timestamp,
        data="tampered",
        nonce=bad.nonce,
        hash=bad.hash,
    )

    replaced = resolve_fork(current=current, candidate=fake)
    assert replaced is False
    assert len(current) == 3


# ---------------------------------------------------------------------------
# Fork simulation — two miners, same tip
# ---------------------------------------------------------------------------


def test_fork_simulation_two_miners_same_tip():
    """Two nodes start from the same genesis and each mine different blocks.
    
    This creates a fork. A third node should adopt the longer chain.
    """
    node_a = Blockchain(difficulty=1)
    node_b = Blockchain(difficulty=1)

    miner_a = Wallet.create()
    miner_b = Wallet.create()

    node_a.mine_block(
        transactions=[],
        miner_address=miner_a.public_key_hex(),
        timestamp=10.0,
    )
    node_a.mine_block(
        transactions=[],
        miner_address=miner_a.public_key_hex(),
        timestamp=11.0,
    )

    node_b.mine_block(
        transactions=[],
        miner_address=miner_b.public_key_hex(),
        timestamp=20.0,
    )
    node_b.mine_block(
        transactions=[],
        miner_address=miner_b.public_key_hex(),
        timestamp=21.0,
    )
    node_b.mine_block(
        transactions=[],
        miner_address=miner_b.public_key_hex(),
        timestamp=22.0,
    )

    assert len(node_a) == 3  # genesis + 2 mined
    assert len(node_b) == 4  # genesis + 3 mined

    assert node_a.latest_block().hash != node_b.latest_block().hash

    observer = Blockchain(difficulty=1)
    resolve_fork(current=observer, candidate=node_a)
    assert len(observer) == 3

    resolve_fork(current=observer, candidate=node_b)
    assert len(observer) == 4
    assert observer.latest_block().hash == node_b.latest_block().hash


def test_fork_with_transactions():
    """Fork where both branches contain different transactions."""
    alice = Wallet.create()
    bob = Wallet.create()
    charlie = Wallet.create()

    branch_a = Blockchain(difficulty=1)
    branch_b = Blockchain(difficulty=1)

    branch_a.mine_block(transactions=[], miner_address=alice.public_key_hex(), timestamp=1.0)

    tx_a = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=10.0,
        timestamp=2.0,
    )
    branch_a.mine_block(
        transactions=[tx_a],
        miner_address=alice.public_key_hex(),
        timestamp=3.0,
    )

    branch_b.mine_block(transactions=[], miner_address=charlie.public_key_hex(), timestamp=10.0)
    branch_b.mine_block(transactions=[], miner_address=charlie.public_key_hex(), timestamp=11.0)
    branch_b.mine_block(transactions=[], miner_address=charlie.public_key_hex(), timestamp=12.0)

    assert len(branch_a) == 3
    assert len(branch_b) == 4

    replaced = resolve_fork(current=branch_a, candidate=branch_b)
    assert replaced is True
    assert len(branch_a) == 4
    assert branch_a.get_balance(bob.public_key_hex()) == 0.0
    assert branch_a.get_balance(charlie.public_key_hex()) == MINING_REWARD * 3


def test_adversarial_chain_with_wrong_genesis():
    """An attacker sends a chain with a different genesis block."""
    legit = Blockchain(difficulty=1)
    _mine_n_blocks(legit, 3)

    fake_genesis = Block.new(
        index=0,
        previous_hash="FAKE",
        data="Evil Genesis",
        timestamp=0.0,
    )
    attacker = Blockchain(difficulty=1, genesis=fake_genesis)
    _mine_n_blocks(attacker, 10)

    replaced = resolve_fork(current=legit, candidate=attacker)
    assert replaced is False
    assert len(legit) == 4

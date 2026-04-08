"""Tests for Week 1: Block + Blockchain + validation."""

from minichain.app.core.block import Block, hash_block_payload
from minichain.app.core.blockchain import (
    GENESIS_PREVIOUS_HASH,
    Blockchain,
    create_genesis_block,
)


def test_hash_block_payload_is_deterministic():
    h = hash_block_payload(1, "abc", 123.45, "hello", nonce=0)
    assert h == hash_block_payload(1, "abc", 123.45, "hello", nonce=0)
    assert len(h) == 64


def test_genesis_block():
    g = create_genesis_block("custom", timestamp=1.0)
    assert g.index == 0
    assert g.previous_hash == GENESIS_PREVIOUS_HASH
    assert g.data == "custom"
    assert g.timestamp == 1.0
    assert g.is_hash_valid()


def test_block_new_computes_hash():
    b = Block.new(index=1, previous_hash="prevhash", data="data", timestamp=2.0)
    assert b.computed_hash() == b.hash
    assert b.is_hash_valid()


def test_blockchain_starts_with_genesis():
    chain = Blockchain()
    assert len(chain) == 1
    assert chain.latest_block().index == 0
    assert chain.is_valid()


def test_add_block_appends_and_stays_valid():
    chain = Blockchain()
    b1 = chain.add_block("first real block", timestamp=10.0)
    assert b1.index == 1
    assert b1.previous_hash == chain.blocks[0].hash
    b2 = chain.add_block("second", timestamp=11.0)
    assert b2.index == 2
    assert len(chain) == 3
    assert chain.is_valid()


def test_invalid_tampered_hash_detected():
    chain = Blockchain()
    chain.add_block("ok", timestamp=1.0)
    # Mutate internal list (simulates tampering): replace hash with wrong value
    bad = chain._blocks[-1]
    tampered = Block(
        index=bad.index,
        previous_hash=bad.previous_hash,
        timestamp=bad.timestamp,
        data="changed",
        nonce=bad.nonce,
        hash=bad.hash,
    )
    chain._blocks[-1] = tampered
    assert not chain.is_valid()


def test_invalid_previous_link_detected():
    chain = Blockchain()
    chain.add_block("a", timestamp=1.0)
    tip = chain.latest_block()
    broken = Block.new(index=tip.index + 1, previous_hash="not the real previous hash", data="b", timestamp=2.0)
    chain._blocks.append(broken)
    assert not chain.is_valid()


def test_custom_genesis_blockchain():
    g = create_genesis_block("mine", timestamp=0.0)
    chain = Blockchain(genesis=g)
    assert chain.is_valid()
    assert chain.latest_block().data == "mine"

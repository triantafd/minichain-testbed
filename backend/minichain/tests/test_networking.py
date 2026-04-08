"""Tests for Week 4: FastAPI networking endpoints."""

import pytest
from fastapi.testclient import TestClient

from minichain.app.api.main import create_app
from minichain.app.api.node import Node
from minichain.app.api import routes as routes_module
from minichain.app.core.wallet import Wallet


@pytest.fixture(autouse=True)
def fresh_node():
    """Give every test a clean node with difficulty=1 (fast mining)."""
    node = Node(difficulty=1)
    routes_module.set_node(node)
    yield node
    routes_module.set_node(Node(difficulty=2))


@pytest.fixture()
def client():
    app = create_app()
    return TestClient(app)


# ── Wallet helpers ────────────────────────────────────────────────────────

@pytest.fixture()
def alice():
    return Wallet.create()


@pytest.fixture()
def bob():
    return Wallet.create()


# ── GET /chain ────────────────────────────────────────────────────────────

def test_get_chain_returns_genesis(client):
    resp = client.get("/chain")
    assert resp.status_code == 200
    data = resp.json()
    assert data["length"] == 1
    assert len(data["chain"]) == 1
    assert data["chain"][0]["index"] == 0


# ── POST /transactions/new ───────────────────────────────────────────────

def test_create_transaction(client, alice, bob):
    resp = client.post("/transactions/new", json={
        "sender_private_key_hex": alice.private_key_hex(),
        "recipient": bob.public_key_hex(),
        "amount": 5.0,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"] == "Transaction added to mempool"
    assert data["transaction"]["amount"] == 5.0


def test_create_transaction_invalid_key(client, bob):
    resp = client.post("/transactions/new", json={
        "sender_private_key_hex": "not_a_valid_hex_key",
        "recipient": bob.public_key_hex(),
        "amount": 5.0,
    })
    assert resp.status_code == 400


def test_create_transaction_zero_amount(client, alice, bob):
    resp = client.post("/transactions/new", json={
        "sender_private_key_hex": alice.private_key_hex(),
        "recipient": bob.public_key_hex(),
        "amount": 0,
    })
    assert resp.status_code == 422  # pydantic validation (gt=0)


# ── GET /transactions/pending ────────────────────────────────────────────

def test_pending_transactions(client, alice, bob):
    client.post("/transactions/new", json={
        "sender_private_key_hex": alice.private_key_hex(),
        "recipient": bob.public_key_hex(),
        "amount": 3.0,
    })
    resp = client.get("/transactions/pending")
    assert resp.status_code == 200
    assert resp.json()["count"] == 1


# ── POST /mine ────────────────────────────────────────────────────────────

def test_mine_empty_mempool(client, alice):
    resp = client.post("/mine", json={
        "miner_address": alice.public_key_hex(),
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["block"]["index"] == 1
    assert "mined successfully" in data["message"]


def test_mine_with_transaction(client, alice, bob):
    client.post("/transactions/new", json={
        "sender_private_key_hex": alice.private_key_hex(),
        "recipient": bob.public_key_hex(),
        "amount": 7.0,
    })
    resp = client.post("/mine", json={
        "miner_address": alice.public_key_hex(),
    })
    assert resp.status_code == 200
    assert resp.json()["block"]["index"] == 1

    pending = client.get("/transactions/pending").json()
    assert pending["count"] == 0


# ── GET /balance/{address} ────────────────────────────────────────────────

def test_balance_after_mining(client, alice):
    client.post("/mine", json={
        "miner_address": alice.public_key_hex(),
    })
    resp = client.get(f"/balance/{alice.public_key_hex()}")
    assert resp.status_code == 200
    assert resp.json()["balance"] == 50.0


# ── POST /peers/register & GET /peers ─────────────────────────────────────

def test_register_and_list_peers(client):
    resp = client.post("/peers/register", json={
        "peer_address": "http://localhost:5001",
    })
    assert resp.status_code == 200
    assert "http://localhost:5001" in resp.json()["peers"]

    resp = client.get("/peers")
    assert resp.status_code == 200
    assert len(resp.json()["peers"]) == 1


def test_register_duplicate_peer(client):
    client.post("/peers/register", json={"peer_address": "http://localhost:5001"})
    resp = client.post("/peers/register", json={"peer_address": "http://localhost:5001"})
    assert resp.json()["message"] == "Peer already known"
    assert len(resp.json()["peers"]) == 1


# ── POST /sync (no peers → stays the same) ───────────────────────────────

def test_sync_no_peers(client):
    resp = client.post("/sync")
    assert resp.status_code == 200
    assert resp.json()["message"] == "Chain is already up to date"


# ── Full flow: create tx → mine → check balance ──────────────────────────

def test_full_flow(client, alice, bob):
    client.post("/mine", json={"miner_address": alice.public_key_hex()})

    client.post("/transactions/new", json={
        "sender_private_key_hex": alice.private_key_hex(),
        "recipient": bob.public_key_hex(),
        "amount": 15.0,
    })

    client.post("/mine", json={"miner_address": alice.public_key_hex()})

    alice_bal = client.get(f"/balance/{alice.public_key_hex()}").json()["balance"]
    bob_bal = client.get(f"/balance/{bob.public_key_hex()}").json()["balance"]

    assert alice_bal == 50.0 + 50.0 - 15.0  # two rewards minus send
    assert bob_bal == 15.0

    chain = client.get("/chain").json()
    assert chain["length"] == 3

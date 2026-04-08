# MiniChain: A Modular Blockchain Testbed for Consensus and Adversarial Network Experiments

MiniChain is a modular blockchain prototype built in Python for studying consensus mechanisms, peer-to-peer networking, and adversarial behavior. It implements a full Proof-of-Work (PoW) blockchain from scratch — including blocks, signed transactions, mining, mempool management, multi-node networking, longest-chain consensus, and security hardening — accompanied by reproducible experiments and matplotlib visualizations.

## Motivation

Understanding blockchain systems requires hands-on implementation. Academic papers describe protocols abstractly, but building a working system exposes the real engineering trade-offs: how difficulty affects mining time exponentially, why forks occur when propagation lags behind block production, and how balance validation prevents double-spending. MiniChain provides a concrete, testable platform for exploring these questions.

## Features

- **Blockchain core** — immutable blocks with SHA-256 hashing and full chain validation
- **ECDSA wallets** — keypair generation, transaction signing, and signature verification (secp256k1)
- **Signed transactions** — sender authentication, replay protection, tamper detection
- **Mempool** — pending transaction pool with duplicate and signature checks
- **Proof-of-Work mining** — configurable difficulty, mining rewards, balance tracking
- **FastAPI networking** — REST API for multi-node communication
- **Peer management** — node registration, chain synchronization
- **Longest-chain consensus** — fork detection and resolution
- **Security hardening** — balance validation, double-spend prevention, forged signature rejection
- **Experiments** — mining time, throughput, sync delay, fork simulation with matplotlib plots
- **96 automated tests** — covering core logic, networking, security attacks, and experiments

## Architecture

```
backend/
├── minichain/
│   ├── app/
│   │   ├── core/               # Blockchain primitives
│   │   │   ├── block.py        # Block dataclass, SHA-256 hashing, PoW
│   │   │   ├── blockchain.py   # Chain management, mining, balances, validation
│   │   │   ├── transaction.py  # Signed transactions with ECDSA
│   │   │   ├── wallet.py       # Keypair generation and signing
│   │   │   ├── mempool.py      # Pending transaction pool
│   │   │   └── consensus.py    # Longest-chain rule, fork resolution
│   │   ├── api/                # FastAPI node
│   │   │   ├── main.py         # App factory and uvicorn runner
│   │   │   ├── routes.py       # REST endpoints
│   │   │   ├── schemas.py      # Pydantic request/response models
│   │   │   └── node.py         # Node object (chain + mempool + peers)
│   │   ├── network/
│   │   │   └── peer_manager.py # Peer node tracking
│   │   └── experiments/        # Performance and network experiments
│   │       ├── exp_mining_time.py
│   │       ├── exp_throughput.py
│   │       ├── exp_network_sim.py
│   │       └── run_all.py      # Run all experiments
│   └── tests/                  # pytest test suite (96 tests)
│       ├── test_blockchain_core.py
│       ├── test_transactions_wallets.py
│       ├── test_mempool_mining.py
│       ├── test_networking.py
│       ├── test_consensus.py
│       ├── test_security.py
│       └── test_experiments.py
├── requirements.txt
├── pytest.ini
└── README.md
```

### Design decisions

- **Immutable dataclasses** — `Block` and `Transaction` use `@dataclass(frozen=True, slots=True)` to prevent accidental mutation, mirroring the immutability guarantee of real blockchains
- **Factory methods** — `Block.new()` and `Transaction.create()` handle hashing and signing during construction so objects are always in a valid state
- **Separation of concerns** — consensus logic is isolated from the blockchain class; the mempool is separate from the chain; the API layer is decoupled from core logic
- **Deterministic testing** — all timestamps can be injected, making tests reproducible

## Setup

Requires **Python 3.10+**.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Running tests

```bash
cd backend
source .venv/bin/activate
pytest
```

All 96 tests should pass in under 2 seconds.

## Running a node

Start a single node on port 5000:

```bash
cd backend
source .venv/bin/activate
python -m minichain.app.api.main 5000
```

The API is available at `http://localhost:5000`. FastAPI auto-generates interactive docs at `http://localhost:5000/docs`.

### Running a 3-node network

Open three terminals:

```bash
# Terminal 1
python -m minichain.app.api.main 5000

# Terminal 2
python -m minichain.app.api.main 5001

# Terminal 3
python -m minichain.app.api.main 5002
```

Register peers (each node must know about the others):

```bash
curl -X POST http://localhost:5000/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5001"}'

curl -X POST http://localhost:5000/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5002"}'

curl -X POST http://localhost:5001/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5000"}'

curl -X POST http://localhost:5001/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5002"}'

curl -X POST http://localhost:5002/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5000"}'

curl -X POST http://localhost:5002/peers/register \
  -H "Content-Type: application/json" \
  -d '{"peer_address": "http://localhost:5001"}'
```

## Example usage

### Create a transaction and mine a block

```bash
# Submit a transaction (server signs it using the provided private key)
curl -X POST http://localhost:5000/transactions/new \
  -H "Content-Type: application/json" \
  -d '{
    "sender_private_key_hex": "<your-private-key-hex>",
    "recipient": "<recipient-public-key-hex>",
    "amount": 10.0
  }'

# Mine a block (includes all pending transactions + mining reward)
curl -X POST http://localhost:5000/mine \
  -H "Content-Type: application/json" \
  -d '{"miner_address": "<your-public-key-hex>"}'

# View the full chain
curl http://localhost:5000/chain

# Check a balance
curl http://localhost:5000/balance/<public-key-hex>

# Sync with peers (adopt longest valid chain)
curl -X POST http://localhost:5000/sync
```

### Submit a pre-signed transaction (recommended)

The `/transactions/submit` endpoint accepts pre-signed transactions so the private key never leaves the client:

```bash
curl -X POST http://localhost:5000/transactions/submit \
  -H "Content-Type: application/json" \
  -d '{
    "sender": "<sender-public-key-hex>",
    "recipient": "<recipient-public-key-hex>",
    "amount": 5.0,
    "timestamp": 1700000000.0,
    "signature": "<hex-encoded-ecdsa-signature>"
  }'
```

## API endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/chain` | Return the full blockchain |
| `GET` | `/balance/{address}` | Get balance for a public key |
| `POST` | `/transactions/new` | Create and sign a transaction (sends private key) |
| `POST` | `/transactions/submit` | Submit a pre-signed transaction (no private key needed) |
| `GET` | `/transactions/pending` | List pending mempool transactions |
| `POST` | `/mine` | Mine a block with pending transactions |
| `POST` | `/peers/register` | Register a peer node |
| `GET` | `/peers` | List known peers |
| `POST` | `/sync` | Sync chain with all peers (longest-chain rule) |

## Consensus model

MiniChain uses the **longest-chain rule** (Nakamoto consensus):

1. Each node maintains its own copy of the blockchain
2. When a node mines a block, it appends it to its local chain
3. When `/sync` is called, the node queries all peers for their chains
4. If a peer has a **strictly longer** chain that passes full validation (genesis check, hash linkage, index ordering, and optionally PoW difficulty), the node replaces its own chain
5. This guarantees eventual consistency — all honest nodes converge to the same chain

Fork resolution: when two nodes mine a block at the same time, a temporary fork exists. The fork resolves naturally when one side mines the next block first, making its chain longer. All other nodes adopt it on the next sync.

## Security assumptions

MiniChain defends against:

- **Forged signatures** — every transaction is verified against the sender's public key using ECDSA (secp256k1). Tampered amounts, recipients, or timestamps invalidate the signature.
- **Double spending** — `validate_transactions()` tracks cumulative debits per sender within a batch. If Alice has 50 coins and submits two 50-coin transactions, only the first is accepted.
- **Insufficient balance** — transactions exceeding the sender's on-chain balance are rejected at mining time.
- **Replay attacks** — re-submitting a previously mined transaction fails because the sender's balance has already been debited.
- **Malicious blocks** — tampered block data, wrong `previous_hash`, or inserted blocks are caught by `is_valid()`.
- **Duplicate transactions** — the mempool rejects transactions with identical sender, recipient, amount, and timestamp.

**Not defended against** (known limitations):
- 51% attacks (inherent to PoW with small networks)
- Sybil attacks (no identity verification)
- Network-level attacks (no encryption on peer communication)

## Experiments

Run all experiments:

```bash
cd backend
source .venv/bin/activate
python -m minichain.app.experiments.run_all
```

Plots are saved to `backend/results1/`.

### Experiment 1: Mining Time vs. PoW Difficulty

Mines 10 blocks at each difficulty level (1–5) and records wall-clock time per block. Demonstrates the exponential relationship between difficulty and mining time — the core mechanism controlling block production rate in PoW systems.

### Experiment 2: Transaction Throughput

Creates batches of 10/25/50/100 signed transactions and measures validation time (ECDSA signature checks + balance verification) vs. mining time (PoW nonce search). Shows that signature verification dominates processing time at low difficulty.

### Experiment 3: Network Simulation

- **3a — Sync delay**: measures chain propagation time across 3/5/7/10 nodes
- **3b — Fork simulation**: two nodes mine concurrently, measures fork frequency and resolution time
- **3c — 3 vs 5 nodes**: compares total mining+sync time and effective throughput

## Results

Key findings from the experiments:

| Metric | Value |
|--------|-------|
| Mining time (difficulty=1) | ~0.00004s |
| Mining time (difficulty=5) | ~1.5–1.8s |
| Transaction throughput | ~750–800 tx/s (difficulty=1) |
| Sync delay (3 nodes) | ~0.01ms |
| Sync delay (10 nodes) | ~0.03ms |
| Fork rate (2 concurrent miners) | 100% |
| Fork resolution time | ~0.03–0.08ms |

These measurements are from in-process simulations (no real network latency). In a real deployment with HTTP overhead, throughput would be lower and sync delay would be dominated by network round-trip time.

## Limitations

- **In-memory only** — the blockchain is not persisted to disk; restarting a node loses all data
- **No transaction fees** — miners receive a fixed block reward (50 coins) but no transaction fees
- **No UTXO model** — uses account-based balances computed by scanning all blocks (O(n) per query)
- **No Merkle tree** — block data is a flat JSON string, not a Merkle root of transactions
- **Single-threaded mining** — PoW runs in the main thread; the API blocks during mining
- **No peer discovery** — peers must be registered manually; no gossip protocol
- **No encryption** — peer communication is plain HTTP

## Future work

- **Proof-of-Stake (PoS)** — replace PoW with stake-based block production
- **PBFT consensus** — implement Byzantine fault-tolerant consensus for permissioned settings
- **Gossip protocol** — automatic peer discovery and block propagation
- **Persistent storage** — save chain to disk (SQLite or LevelDB)
- **Merkle trees** — efficient transaction verification
- **Smart contracts** — integrate MiniVM (see `02_minivm_plan.md`) for programmable transactions
- **Docker deployment** — containerized multi-node setup
- **Formal verification** — prove safety/liveness properties of the consensus protocol

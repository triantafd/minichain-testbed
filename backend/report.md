# MiniChain: Technical Report

## Abstract

This report documents the design, implementation, and experimental evaluation of MiniChain, a modular Proof-of-Work blockchain prototype. MiniChain implements the full lifecycle of a blockchain system: block creation with SHA-256 hashing, ECDSA-signed transactions, mempool management, configurable PoW mining, multi-node networking via REST APIs, longest-chain consensus with fork resolution, and security hardening against common attack vectors. We evaluate the system through three experiments measuring mining time scaling, transaction throughput, and network synchronization behavior. Results confirm the expected exponential relationship between PoW difficulty and mining time, demonstrate ~780 tx/s throughput at low difficulty, and characterize fork dynamics in multi-node configurations.

## 1. Introduction

Blockchain technology enables decentralized consensus without a trusted central authority. While production systems like Bitcoin and Ethereum handle thousands of transactions daily, their complexity makes them difficult to study in isolation. MiniChain addresses this by providing a minimal but complete implementation that captures the essential mechanisms: cryptographic linking of blocks, digital signatures for transaction authentication, Proof-of-Work for Sybil resistance, and the longest-chain rule for consensus.

The system is implemented in Python using immutable dataclasses for blocks and transactions, FastAPI for node communication, and ECDSA (secp256k1) for digital signatures. The codebase is structured for clarity and testability, with 96 automated tests covering core logic, networking, security attacks, and experiment validation.

## 2. System Architecture

### 2.1 Block Structure

Each block is an immutable dataclass containing six fields: `index`, `previous_hash`, `timestamp`, `data`, `nonce`, and `hash`. The hash is computed as `SHA-256(index|previous_hash|timestamp|data|nonce)`. Immutability (`frozen=True`) enforces at the language level the same guarantee that blockchains provide cryptographically — once created, a block cannot be altered.

### 2.2 Transactions and Wallets

Transactions represent value transfers between wallets. Each wallet holds an ECDSA keypair (secp256k1 curve). When creating a transaction, the sender's private key signs a canonical JSON representation of `{sender, recipient, amount, timestamp}`. Verification uses only the public key and signature — the private key is never stored or transmitted by the system.

The `Transaction.create()` factory method signs automatically during construction, ensuring that every `Transaction` object holds a valid signature by design. This eliminates an entire class of bugs where unsigned transactions could enter the system.

### 2.3 Mempool

The mempool holds unconfirmed transactions between submission and mining. It performs three validation checks before accepting a transaction:
1. **Signature verification** — rejects forged or tampered transactions
2. **Positive amount check** — rejects zero or negative values
3. **Duplicate detection** — rejects transactions with identical sender, recipient, amount, and timestamp

### 2.4 Mining (Proof-of-Work)

Mining implements the standard PoW algorithm: increment a nonce until the block's SHA-256 hash begins with `difficulty` number of leading zeros. The miner receives a fixed reward of 50 coins via a coinbase transaction prepended to the block.

Before including transactions in a block, `validate_transactions()` checks each sender's on-chain balance minus already-committed debits within the same batch. This prevents double-spending and overspending at the mining level.

### 2.5 Networking

Each node exposes a FastAPI REST API with endpoints for chain retrieval, transaction submission, mining, peer registration, and chain synchronization. Nodes are independent processes that communicate over HTTP. The `/sync` endpoint implements the longest-chain rule by querying all peers and adopting the longest valid chain.

### 2.6 Consensus

The consensus module implements the longest-chain rule:
- `validate_chain()` — full chain validation (genesis, hash linkage, indices, optional difficulty check)
- `is_longer_chain()` — strict length comparison
- `resolve_fork()` — replaces the current chain if a candidate is longer and valid
- `build_chain_from_block_dicts()` — reconstructs a chain from serialized peer data with malformed-input protection

## 3. Security Analysis

### 3.1 Threats Addressed

| Attack | Defense mechanism |
|--------|-------------------|
| Forged signature | ECDSA verification rejects any signature not matching the sender's public key and the exact payload |
| Tampered transaction | Changing any field (amount, recipient, timestamp) invalidates the signature |
| Impersonation | Signing with key A but claiming sender is key B fails verification |
| Double spending | `validate_transactions()` tracks cumulative debits per sender within a block |
| Insufficient balance | Transactions exceeding on-chain balance are rejected before mining |
| Replay attack | Re-submitted mined transactions fail because the sender's balance has been debited |
| Malicious blocks | `is_valid()` detects tampered data, broken hash links, and inserted blocks |
| Duplicate transactions | Mempool rejects transactions matching existing entries on all four fields |

### 3.2 Known Limitations

The system does not defend against 51% attacks (an attacker controlling majority hashpower could rewrite the chain), Sybil attacks (no identity verification for peers), or network-level attacks (peer communication is unencrypted HTTP). These are inherent to the simplified design and would require additional infrastructure (proof-of-stake, peer reputation, TLS) to address.

## 4. Experiments

### 4.1 Mining Time vs. Difficulty

**Setup:** For each difficulty level d in {1, 2, 3, 4, 5}, mine 10 blocks with empty transaction lists and record the wall-clock time per block.

**Results:**

| Difficulty | Mean time (s) | Std dev (s) |
|------------|---------------|-------------|
| 1 | ~0.00004 | ~0.00002 |
| 2 | ~0.0004 | ~0.0004 |
| 3 | ~0.006 | ~0.006 |
| 4 | ~0.16 | ~0.12 |
| 5 | ~1.7 | ~1.5 |

**Analysis:** Each additional difficulty level increases mining time by approximately 16x (one hex digit), confirming the expected exponential relationship. The high standard deviation at difficulty 5 reflects PoW's inherent randomness — finding a valid nonce is a Bernoulli process where the expected number of trials is 16^d. This is the mechanism that Bitcoin uses to maintain a ~10-minute block interval regardless of total network hashpower.

### 4.2 Transaction Throughput

**Setup:** Create batches of N signed transactions (N = 10, 25, 50, 100) from a funded wallet, measure validation time (ECDSA signature checks + balance verification) and mining time (PoW at difficulty 1), compute effective throughput as accepted_txs / total_time. Repeat 3 rounds per batch size.

**Results:**

| Batch size | Validation (ms) | Mining (ms) | Throughput (tx/s) |
|------------|-----------------|-------------|-------------------|
| 10 | ~13 | ~0.1 | ~760 |
| 25 | ~33 | ~0.2 | ~760 |
| 50 | ~64 | ~0.5 | ~780 |
| 100 | ~127 | ~0.5 | ~780 |

**Analysis:** Validation time scales linearly with batch size (~1.3ms per transaction), dominated by ECDSA signature verification. Mining time is negligible at difficulty 1. Throughput is roughly constant at ~780 tx/s because the per-transaction cost is fixed. For context, Bitcoin processes ~7 tx/s and Ethereum (pre-PoS) ~15 tx/s — our higher number reflects the absence of network overhead and low difficulty.

### 4.3 Network Simulation

**4.3a — Sync Delay:** One node mines a block and broadcasts to all peers. Measured at 3, 5, 7, and 10 nodes over 5 rounds each. Sync delay scales linearly with node count (0.01ms at 3 nodes to 0.03ms at 10 nodes), reflecting the O(n) cost of sequential peer updates.

**4.3b — Fork Simulation:** Two randomly selected nodes mine concurrently in a 5-node network, repeated 20 rounds. Forks occurred in 100% of rounds (expected, since both miners operate independently). Fork resolution (one miner mines an additional block, all others adopt the longer chain) completed in ~0.04ms on average.

**4.3c — 3 vs 5 Nodes:** Round-robin mining of 10 blocks with broadcast after each. The 5-node configuration took ~50% longer than 3 nodes due to increased sync overhead, producing ~14,000 blocks/s vs. ~22,000 blocks/s. This illustrates the scalability-decentralization trade-off: more nodes improve resilience but reduce throughput.

## 5. Discussion

The experimental results validate three fundamental blockchain properties:

1. **PoW provides adjustable security** — the exponential difficulty-time relationship means the system can trade latency for security by tuning a single parameter.

2. **Signature verification is the computational bottleneck** — at low difficulty, ECDSA verification consumes >99% of block processing time. Real blockchains address this through batch verification and hardware acceleration.

3. **Network size affects performance linearly** — sync cost grows with node count, creating a direct trade-off between decentralization and throughput. This is one facet of the blockchain trilemma (decentralization vs. scalability vs. security).

## 6. Conclusion

MiniChain demonstrates that a complete blockchain system — with cryptographic integrity, digital signatures, Proof-of-Work consensus, multi-node networking, and security hardening — can be built in a modular, testable fashion. The 96-test suite verifies correctness across normal operations and adversarial scenarios. The three experiments provide quantitative insight into the performance characteristics that govern real blockchain design decisions. The codebase serves as a foundation for further research into alternative consensus mechanisms, smart contract execution, and network topology effects.

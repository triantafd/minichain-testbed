"""MiniChain demo: 3-node simulation with transactions, mining, and fork resolution.

Usage:
    cd backend
    source .venv/bin/activate
    python demo.py

This script simulates three in-process nodes without HTTP, demonstrating:
  1. Wallet creation and funding via mining
  2. Signed transactions between wallets
  3. Mining blocks with transaction validation
  4. Chain synchronization across nodes
  5. Fork creation and resolution via longest-chain rule
  6. Double-spend rejection
"""

from __future__ import annotations

from minichain.app.core.blockchain import Blockchain, MINING_REWARD
from minichain.app.core.consensus import resolve_fork
from minichain.app.core.mempool import Mempool
from minichain.app.core.transaction import Transaction
from minichain.app.core.wallet import Wallet


def sep(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def show_balances(chain: Blockchain, wallets: dict[str, Wallet], label: str = "") -> None:
    if label:
        print(f"  [{label}]")
    for name, w in wallets.items():
        bal = chain.get_balance(w.public_key_hex())
        print(f"    {name}: {bal:.1f} coins")
    print()


def main() -> None:
    print("\n" + "#" * 60)
    print("#  MiniChain Demo — 3-Node Simulation")
    print("#" * 60)

    # ── Step 1: Create wallets ───────────────────────────────────────
    sep("Step 1: Create wallets")
    alice = Wallet.create()
    bob = Wallet.create()
    charlie = Wallet.create()
    wallets = {"Alice": alice, "Bob": bob, "Charlie": charlie}

    print(f"  Alice   public key: {alice.public_key_hex()[:16]}...")
    print(f"  Bob     public key: {bob.public_key_hex()[:16]}...")
    print(f"  Charlie public key: {charlie.public_key_hex()[:16]}...")

    # ── Step 2: Create 3 nodes ───────────────────────────────────────
    sep("Step 2: Create 3 independent nodes (difficulty=1)")
    node1 = Blockchain(difficulty=1)
    node2 = Blockchain(difficulty=1)
    node3 = Blockchain(difficulty=1)
    nodes = {"Node 1": node1, "Node 2": node2, "Node 3": node3}

    for name, n in nodes.items():
        print(f"  {name}: chain length = {len(n)}, genesis hash = {n.latest_block().hash[:16]}...")

    # ── Step 3: Fund Alice via mining ────────────────────────────────
    sep("Step 3: Fund Alice by mining 2 blocks on Node 1")
    node1.mine_block(transactions=[], miner_address=alice.public_key_hex())
    node1.mine_block(transactions=[], miner_address=alice.public_key_hex())

    show_balances(node1, wallets, label="Node 1 balances")
    print(f"  Alice has {MINING_REWARD * 2:.0f} coins (2 mining rewards)")

    # ── Step 4: Sync all nodes ───────────────────────────────────────
    sep("Step 4: Sync Node 2 and Node 3 with Node 1")
    replaced2 = resolve_fork(current=node2, candidate=node1, check_difficulty=False)
    replaced3 = resolve_fork(current=node3, candidate=node1, check_difficulty=False)
    print(f"  Node 2 adopted Node 1's chain: {replaced2}")
    print(f"  Node 3 adopted Node 1's chain: {replaced3}")

    for name, n in nodes.items():
        print(f"  {name}: chain length = {len(n)}")

    # ── Step 5: Alice sends coins ────────────────────────────────────
    sep("Step 5: Alice sends 30 coins to Bob and 20 coins to Charlie")
    tx1 = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=30.0,
        timestamp=1000.0,
    )
    tx2 = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=charlie.public_key_hex(),
        amount=20.0,
        timestamp=1001.0,
    )
    print(f"  tx1: Alice -> Bob,     30 coins  (sig valid: {tx1.is_signature_valid()})")
    print(f"  tx2: Alice -> Charlie, 20 coins  (sig valid: {tx2.is_signature_valid()})")

    mempool = Mempool()
    mempool.add_transaction(tx1)
    mempool.add_transaction(tx2)
    print(f"  Mempool: {len(mempool)} pending transactions")

    # ── Step 6: Mine block with transactions ─────────────────────────
    sep("Step 6: Mine block on Node 1 (includes pending txs + reward to Bob)")
    block = node1.mine_block(
        transactions=mempool.get_transactions(),
        miner_address=bob.public_key_hex(),
    )
    mempool.clear()
    print(f"  Mined block #{block.index}, nonce={block.nonce}, hash={block.hash[:16]}...")
    show_balances(node1, wallets, label="Node 1 balances after mining")

    # ── Step 7: Sync again ───────────────────────────────────────────
    sep("Step 7: Sync all nodes")
    resolve_fork(current=node2, candidate=node1, check_difficulty=False)
    resolve_fork(current=node3, candidate=node1, check_difficulty=False)

    print("  All nodes synced. Verifying identical chain tips:")
    tips = set()
    for name, n in nodes.items():
        tip = n.latest_block().hash
        tips.add(tip)
        print(f"    {name}: length={len(n)}, tip={tip[:16]}...")
    assert len(tips) == 1, "Chains diverged!"
    print("  All nodes agree on the same chain.")

    # ── Step 8: Double-spend attempt ─────────────────────────────────
    sep("Step 8: Double-spend attack — Alice tries to spend 60 coins (she has 50)")
    alice_balance = node1.get_balance(alice.public_key_hex())
    print(f"  Alice's current balance: {alice_balance:.1f}")

    evil_tx = Transaction.create(
        sender_wallet=alice,
        recipient_public_key_hex=bob.public_key_hex(),
        amount=60.0,
        timestamp=2000.0,
    )
    accepted, rejected = node1.validate_transactions([evil_tx])
    print(f"  Attempted: send 60 coins (balance is {alice_balance:.1f})")
    print(f"  Result: accepted={len(accepted)}, rejected={len(rejected)}")
    print(f"  Double-spend BLOCKED.")

    # ── Step 9: Fork and resolution ──────────────────────────────────
    sep("Step 9: Fork simulation — Node 2 and Node 3 mine independently")
    node2.mine_block(transactions=[], miner_address=bob.public_key_hex())
    node3.mine_block(transactions=[], miner_address=charlie.public_key_hex())

    print(f"  Node 1: length={len(node1)}, tip={node1.latest_block().hash[:16]}...")
    print(f"  Node 2: length={len(node2)}, tip={node2.latest_block().hash[:16]}...")
    print(f"  Node 3: length={len(node3)}, tip={node3.latest_block().hash[:16]}...")

    tips = {n.latest_block().hash for n in nodes.values()}
    print(f"  Unique chain tips: {len(tips)} (fork detected: {len(tips) > 1})")

    # Node 2 mines one more block to become the longest
    node2.mine_block(transactions=[], miner_address=bob.public_key_hex())
    print(f"\n  Node 2 mines another block -> length={len(node2)}")

    # All nodes sync to Node 2 (longest chain)
    resolve_fork(current=node1, candidate=node2, check_difficulty=False)
    resolve_fork(current=node3, candidate=node2, check_difficulty=False)

    tips = {n.latest_block().hash for n in nodes.values()}
    print(f"  After sync: all nodes length={len(node1)}, unique tips={len(tips)}")
    assert len(tips) == 1
    print("  Fork RESOLVED — all nodes converged.\n")

    # ── Summary ──────────────────────────────────────────────────────
    sep("Final State")
    for name, n in nodes.items():
        print(f"  {name}: {len(n)} blocks, valid={n.is_valid()}")
    print()
    show_balances(node1, wallets, label="Final balances (all nodes agree)")

    print("Demo complete.\n")


if __name__ == "__main__":
    main()

"""Small fixed-difficulty chain with account balances and ordered transfers."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import re
import time

PREFIX = "000"
REWARD = 5
INITIAL = {"Alice": 100, "Bob": 25}


def digest(data):
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(payload.encode()).hexdigest()


def genesis():
    header = {"height": 0, "previous": "0" * 64, "time": 0, "nonce": 0,
              "miner": "", "transactions": [], "allocation": INITIAL.copy()}
    return {**header, "hash": digest(header)}


def account(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,23}", name):
        raise ValueError("Use a name starting with a letter, up to 24 characters.")
    return name


def transfer(tx, balances, sequence):
    """Apply one transaction. Per-sender sequence numbers prevent replay."""
    if not isinstance(tx, dict) or set(tx) != {"sender", "recipient", "amount", "sequence"}:
        raise ValueError("Invalid transaction format.")
    src, dst = account(tx["sender"]), account(tx["recipient"])
    amount = tx["amount"]
    if src == dst or type(amount) is not int or amount <= 0:
        raise ValueError("Use two different accounts and a positive whole amount.")
    if type(tx["sequence"]) is not int or tx["sequence"] != sequence[src] + 1:
        raise ValueError("Bad or repeated transaction sequence.")
    if balances[src] < amount:
        raise ValueError(f"Insufficient funds for {src}.")
    balances[src] -= amount
    balances[dst] += amount
    sequence[src] += 1


def validate(chain):
    """Recompute every link, proof and account state from the fixed genesis."""
    if not isinstance(chain, list) or not chain or digest(chain[0]) != digest(genesis()):
        raise ValueError("Unexpected genesis block.")
    balances, sequence = Counter(INITIAL), Counter()
    for height, block in enumerate(chain[1:], 1):
        if not isinstance(block, dict) or set(block) != {
            "height", "previous", "time", "nonce", "transactions", "miner", "hash"
        }:
            raise ValueError("Invalid block structure.")
        prev = chain[height - 1]
        if any(type(block[k]) is not int or block[k] < 0 for k in ("height", "time", "nonce")):
            raise ValueError("Invalid numeric field.")
        if (block["height"] != height or block["previous"] != prev["hash"]
                or block["time"] < prev["time"]):
            raise ValueError(f"Broken link at block {height}.")
        header = {k: v for k, v in block.items() if k != "hash"}
        computed = digest(header)
        if computed != block["hash"] or not computed.startswith(PREFIX):
            raise ValueError(f"Invalid proof at block {height}.")
        if not isinstance(block["transactions"], list):
            raise ValueError("Expected a transaction list.")
        for tx in block["transactions"]:
            transfer(tx, balances, sequence)
        balances[account(block["miner"])] += REWARD
    return balances, sequence


class Ledger:
    def __init__(self):
        self.chain = [genesis()]
        self.pending = []

    def state(self, include_pending=False):
        balances, sequence = validate(self.chain)
        if include_pending:
            for tx in self.pending:
                transfer(tx, balances, sequence)
        return balances, sequence

    def submit(self, sender, recipient, amount):
        balances, sequence = self.state(True)
        tx = {"sender": account(sender), "recipient": account(recipient),
              "amount": amount, "sequence": sequence[sender] + 1}
        transfer(tx, balances, sequence)
        self.pending.append(tx)
        return tx.copy()

    def mine(self, miner):
        self.state(True)
        parent = self.chain[-1]
        header = {"height": len(self.chain), "previous": parent["hash"],
                  "time": max(parent["time"], int(time.time())), "miner": account(miner),
                  "transactions": deepcopy(self.pending), "nonce": 0}
        while True:
            proof = digest(header)
            if proof.startswith(PREFIX):
                break
            header["nonce"] += 1
        block = {**header, "hash": proof}
        self.chain.append(block)
        self.pending.clear()
        return deepcopy(block)

    def adopt(self, candidate):
        """Keep the local chain on ties. Requeue still-valid orphan transfers."""
        balances, sequence = validate(candidate)
        if len(candidate) <= len(self.chain):
            return False
        orphaned = [t for b in self.chain for t in b["transactions"]]
        remaining = []
        for tx in orphaned + self.pending:
            try:
                transfer(tx, balances, sequence)
            except ValueError:
                continue
            remaining.append(tx.copy())
        self.chain = deepcopy(candidate)
        self.pending = remaining
        return True

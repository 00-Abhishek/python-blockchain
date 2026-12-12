import unittest
from copy import deepcopy

from ledger import Ledger, PREFIX, validate, digest, REWARD


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.node = Ledger()

    def test_canonical_digest(self):
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))

    def test_proof_and_reward(self):
        self.node.submit("Alice", "Bob", 20)
        block = self.node.mine("Mira")
        self.assertTrue(block["hash"].startswith(PREFIX))
        self.assertEqual(self.node.state()[0], {"Alice": 80, "Bob": 45, "Mira": REWARD})
        self.assertEqual(self.node.pending, [])

    def test_bad_amounts(self):
        for amount in (-1, 0, 2.0, "1", True, 101):
            with self.assertRaises(ValueError):
                self.node.submit("Alice", "Bob", amount)
        self.assertEqual(self.node.pending, [])

    def test_pending_balance(self):
        self.node.submit("Bob", "Alice", 20)
        with self.assertRaises(ValueError):
            self.node.submit("Bob", "Alice", 6)
        self.assertEqual(self.node.state(True)[0]["Bob"], 5)

    def test_tamper_last_block_and_genesis(self):
        self.node.submit("Alice", "Bob", 10)
        self.node.mine("Miner")
        fake = deepcopy(self.node.chain)
        fake[-1]["transactions"][0]["amount"] = 1
        with self.assertRaises(ValueError):
            validate(fake)
        self.node.chain[0]["time"] = 42
        with self.assertRaises(ValueError):
            self.node.state()

    def test_replayed_transaction(self):
        tx = self.node.submit("Alice", "Bob", 5)
        self.node.mine("Miner")
        self.node.pending.append(tx)
        with self.assertRaises(ValueError):
            self.node.mine("Miner")

    def test_longer_valid_chain_and_requeue(self):
        peer = Ledger()
        self.node.submit("Alice", "Bob", 5)
        self.node.mine("Mira")
        peer.mine("Bob")
        self.assertFalse(self.node.adopt(peer.chain))
        peer.mine("Bob")
        self.assertTrue(self.node.adopt(peer.chain))
        self.assertEqual(self.node.state(True)[0]["Alice"], 95)
        peer.chain[0]["hash"] = "mutated"
        self.node.state()

    def test_reject_malformed_chain(self):
        for candidate in (None, [], {}, [self.node.chain[0], {}]):
            with self.assertRaises(ValueError):
                self.node.adopt(candidate)
        self.assertEqual(len(self.node.chain), 1)

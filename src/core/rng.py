"""Deterministic random number generation utilities."""

import hashlib
import random
import numpy as np


class DeterministicRNG:
    """Wrapper providing seeded Python and NumPy RNGs for reproducible generation."""

    def __init__(self, seed: int) -> None:
        self.seed = int(seed)
        self.py_rng = random.Random(self.seed)
        self.np_rng = np.random.Generator(np.random.PCG64(self.seed))

    def child_seed(self, label: str) -> int:
        """Derive a deterministic 32-bit child seed from the master seed and a label."""
        payload = f"{self.seed}:{label}".encode("utf-8")
        digest = hashlib.sha256(payload).digest()
        return int.from_bytes(digest[:4], byteorder="big", signed=False)

    def spawn(self, label: str) -> "DeterministicRNG":
        """Create an independent child DeterministicRNG for a sub-component."""
        return DeterministicRNG(self.child_seed(label))

    def uniform(self, low: float, high: float) -> float:
        return float(self.np_rng.uniform(low, high))

    def integers(self, low: int, high: int) -> int:
        """Return a random integer in [low, high) deterministically."""
        return int(self.np_rng.integers(low, high))

    def choice(self, seq: list):
        return seq[self.integers(0, len(seq))]

    def sample(self, seq: list, k: int) -> list:
        indices = self.np_rng.choice(len(seq), size=k, replace=False)
        return [seq[int(i)] for i in indices]

    def shuffle(self, seq: list) -> list:
        copy = list(seq)
        self.py_rng.shuffle(copy)
        return copy

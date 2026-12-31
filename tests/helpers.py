"""Shared test helpers: a seeded property runner and a no-network base class."""
import random
import socket
import unittest
from unittest import mock

DEFAULT_SEED = 20240601


def for_all(gen, prop, n=200, seed=DEFAULT_SEED):
    """Run prop(value) for n values drawn from gen(rng).

    On failure, print the seed and failing input, then re-raise.
    """
    rng = random.Random(seed)
    for i in range(n):
        value = gen(rng)
        try:
            prop(value)
        except Exception:
            print(f"\nProperty failed: seed={seed} iteration={i} input={value!r}")
            raise


class NoNetwork(unittest.TestCase):
    """Base class: any real socket connection raises, failing the test."""

    def setUp(self):
        super().setUp()

        def _blocked(*args, **kwargs):
            raise AssertionError("network access attempted in test")

        patcher = mock.patch.object(socket.socket, "connect", _blocked)
        patcher.start()
        self.addCleanup(patcher.stop)

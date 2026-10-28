"""Shared gate for tests that start Pi, compile Lean or open a Lean session."""

import os
import unittest

import pytest

SLOW = os.environ.get("ARENA_SLOW_TESTS") == "1"
_gate = unittest.skipUnless(SLOW, "slow: starts Pi / compiles Lean / opens a Lean session; set ARENA_SLOW_TESTS=1")
# One xdist worker runs every slow test in turn: parallel Lean services exhaust the machine's Lean workers and memory.
_one_worker = pytest.mark.xdist_group("lean")


def slow(target):
    return _one_worker(_gate(target))

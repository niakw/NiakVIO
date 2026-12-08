#!/usr/bin/env python3
"""Typed, bounded historical workflow counters; never media proof."""
from __future__ import annotations


def typed_nonnegative_count(value: object, limit: int) -> int:
    """Reject bool/float/string/structured persisted counts without coercion."""
    if type(limit) is not int or limit < 0:
        raise ValueError("counter limit must be a nonnegative integer")
    if type(value) is not int or value < 0:
        return 0
    return min(value, limit)

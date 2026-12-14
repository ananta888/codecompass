"""Tiny helpers for the sample repository."""

import re


def slugify(value: str) -> str:
    """Return a lowercase, dash-separated slug."""
    return re.sub(r"\s+", "-", value.strip().lower())


def normalize(value: str) -> str:
    """Normalize and slugify in one step."""
    return slugify(value.strip())

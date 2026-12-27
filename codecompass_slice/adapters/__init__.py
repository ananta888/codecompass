"""Optional, syntax-based language adapters. No target code or build scripts run."""

from .parse import LANGUAGES, parse_file
from .resolve import link

__all__ = ["LANGUAGES", "parse_file", "link"]

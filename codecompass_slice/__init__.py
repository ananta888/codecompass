"""CodeCompass vertical slice: repository scan -> graph index -> ranked evidence.

The slice is the first thin end-to-end path through the CodeCompass stack. It
reuses the shared L1 graph kernel (``ananta_codecompass``) without importing
anything from the Ananta hub or worker trees, so it runs standalone (for
example inside a git-submodule checkout).
"""

from .indexer import RepositoryIndexer, SliceIndexResult
from .manifest import SLICE_MANIFEST_SCHEMA, RepositorySnapshot, scan_repository
from .query_service import NODE_RESULT_SCHEMA, QUERY_RESULT_SCHEMA, SliceQueryService

__version__ = "0.1.0"

__all__ = [
    "NODE_RESULT_SCHEMA",
    "QUERY_RESULT_SCHEMA",
    "RepositoryIndexer",
    "RepositorySnapshot",
    "SLICE_MANIFEST_SCHEMA",
    "SliceIndexResult",
    "SliceQueryService",
    "__version__",
]

"""Learning store facade (Milestone 6).

`LearningStore` is the persistent learning database (SQLite) — see
vindex/storage/sqlite_store.py for the implementation.
"""

from vindex.storage.sqlite_store import SQLiteStore as LearningStore

__all__ = ["LearningStore"]

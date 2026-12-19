from __future__ import annotations
import os, sys, time
from pathlib import Path

class SingleInstanceLock:
    def __init__(self, lock_path: str | Path):
        self.lock_path = Path(lock_path)
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = None

    def acquire(self) -> bool:
        try:
            if os.name == 'nt':
                import msvcrt
                self._fh = open(self.lock_path, 'a+b')
                try:
                    msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError:
                    self._fh.close(); self._fh = None
                    return False
                self._fh.seek(0); self._fh.truncate()
                self._fh.write(str(os.getpid()).encode())
                self._fh.flush()
                return True
            else:
                import fcntl
                self._fh = open(self.lock_path, 'a+b')
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                self._fh.seek(0); self._fh.truncate(); self._fh.write(str(os.getpid()).encode()); self._fh.flush()
                return True
        except Exception:
            try:
                if self._fh: self._fh.close()
            except Exception:
                pass
            self._fh = None
            return False

    def release(self) -> None:
        try:
            if self._fh:
                if os.name == 'nt':
                    import msvcrt
                    try:
                        self._fh.seek(0); msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
                    except Exception:
                        pass
                self._fh.close()
        finally:
            self._fh = None

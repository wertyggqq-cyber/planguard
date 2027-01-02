"""Cross-process, thread-aware lock for a PlanGuard project.

Lock files are persistent coordination objects and are intentionally never
removed on release. The OS lock is authoritative across processes; the local
registry supplies thread ownership and reentrancy within one process.
"""
from __future__ import annotations

import os
import stat
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class _Entry:
    condition: threading.Condition = field(default_factory=lambda: threading.Condition(threading.Lock()))
    owner_pid: int | None = None
    owner_tid: int | None = None
    depth: int = 0
    fd: int | None = None
    acquiring: bool = False


_REGISTRY_GUARD = threading.Lock()
_REGISTRY: dict[str, _Entry] = {}


def _is_reparse_point(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return path.is_symlink() or bool(attributes & reparse_flag)


def _canonical_lock_path(path: Path | str) -> tuple[str, Path]:
    raw = Path(path).expanduser()
    if not raw.is_absolute():
        raise ValueError("Project lock path must be absolute.")
    parent = raw.parent
    parent.mkdir(parents=True, exist_ok=True)
    if _is_reparse_point(parent):
        raise RuntimeError("Project lock directory cannot be a symbolic link or reparse point.")
    lexical_parent = Path(os.path.abspath(parent))
    resolved_parent = parent.resolve()
    if os.path.normcase(str(lexical_parent)) != os.path.normcase(str(resolved_parent)):
        raise RuntimeError("Project lock path cannot traverse a symbolic-link directory.")
    target = resolved_parent / raw.name
    if _is_reparse_point(target):
        raise RuntimeError("Project lock file cannot be a symbolic link or reparse point.")
    key = os.path.normcase(str(target))
    return key, target


def _open_lock_file(path: Path) -> int:
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    before = None
    if path.exists():
        if _is_reparse_point(path):
            raise RuntimeError("Project lock file cannot be a symbolic link or reparse point.")
        before = os.stat(path, follow_symlinks=False)
    try:
        fd = os.open(path, flags, 0o600)
    except OSError as exc:
        raise RuntimeError(f"Could not open project lock file safely: {path}") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeError("Project lock path is not a regular file.")
        if info.st_nlink != 1:
            raise RuntimeError("Project lock file must not have hard links.")
        current = os.stat(path, follow_symlinks=False)
        if _is_reparse_point(path):
            raise RuntimeError("Project lock file became a symbolic link or reparse point.")
        if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
            raise RuntimeError("Project lock file changed while it was being opened.")
        if before is not None and (before.st_dev, before.st_ino) != (info.st_dev, info.st_ino):
            raise RuntimeError("Project lock file was replaced while it was being opened.")
        if os.name == "nt":
            # msvcrt byte-range locks require the byte range to exist.
            if info.st_size == 0:
                os.lseek(fd, 0, os.SEEK_SET)
                os.write(fd, bytes(1))
                os.fsync(fd)
        if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
            os.fchmod(fd, 0o600)
        return fd
    except Exception:
        os.close(fd)
        raise


def _lock_os(fd: int, deadline: float | None) -> None:
    if os.name == "posix":
        import fcntl
        if deadline is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Timed out waiting for project lock.")
                time.sleep(0.025)
    elif os.name == "nt":
        import msvcrt
        while True:
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if deadline is not None and time.monotonic() >= deadline:
                    raise TimeoutError("Timed out waiting for project lock.")
                time.sleep(0.025)
    else:
        raise RuntimeError(f"Unsupported lock platform: {os.name}")


def _unlock_os(fd: int) -> None:
    if os.name == "posix":
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)
    elif os.name == "nt":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        raise RuntimeError(f"Unsupported lock platform: {os.name}")


class ProjectLock:
    """Exclusive project lock with thread ownership and same-thread reentrancy."""

    def __init__(self, path: Path | str, timeout: float | None = None):
        self.key, self.path = _canonical_lock_path(path)
        if timeout is not None and timeout < 0:
            raise ValueError("timeout must be non-negative or None")
        self.timeout = timeout
        with _REGISTRY_GUARD:
            self._entry = _REGISTRY.setdefault(self.key, _Entry())
        self._held_by_this_context = False

    def acquire(self) -> "ProjectLock":
        tid = threading.get_ident()
        deadline = None if self.timeout is None else time.monotonic() + self.timeout
        entry = self._entry

        with entry.condition:
            if entry.owner_tid == tid:
                entry.depth += 1
                self._held_by_this_context = True
                return self
            while entry.owner_tid is not None or entry.acquiring:
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    raise TimeoutError("Timed out waiting for project lock in this process.")
                entry.condition.wait(remaining)
            entry.acquiring = True

        fd: int | None = None
        try:
            fd = _open_lock_file(self.path)
            _lock_os(fd, deadline)
            with entry.condition:
                entry.fd = fd
                entry.owner_pid = os.getpid()
                entry.owner_tid = tid
                entry.depth = 1
                entry.acquiring = False
                self._held_by_this_context = True
                entry.condition.notify_all()
            return self
        except Exception:
            if fd is not None:
                try:
                    _unlock_os(fd)
                except Exception:
                    pass
                try:
                    os.close(fd)
                except OSError:
                    pass
            with entry.condition:
                entry.acquiring = False
                entry.condition.notify_all()
            raise

    def release(self) -> None:
        if not self._held_by_this_context:
            return
        tid = threading.get_ident()
        entry = self._entry
        with entry.condition:
            if entry.owner_tid != tid:
                raise RuntimeError("Project lock can only be released by its owning thread.")
            if entry.depth > 1:
                entry.depth -= 1
                self._held_by_this_context = False
                return
            fd = entry.fd
            if fd is None:
                raise RuntimeError("Project lock registry is missing its OS handle.")
            # Keep ownership and the descriptor registered if unlock fails.
            _unlock_os(fd)
            os.close(fd)
            entry.fd = None
            entry.owner_pid = None
            entry.owner_tid = None
            entry.depth = 0
            self._held_by_this_context = False
            entry.condition.notify_all()

    def __enter__(self) -> "ProjectLock":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.release()
        return False

    @property
    def depth(self) -> int:
        with self._entry.condition:
            if self._entry.owner_tid != threading.get_ident():
                return 0
            return self._entry.depth

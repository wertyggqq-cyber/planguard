from __future__ import annotations

import multiprocessing
import os
import threading
import time
from pathlib import Path

import pytest

from planguard.project_lock import ProjectLock


def _try_acquire(path: str, acquired, release) -> None:
    with ProjectLock(path, timeout=5):
        acquired.set()
        release.wait(5)


def test_lock_is_reentrant_in_same_thread(tmp_path):
    path = tmp_path / "locks" / "project.lock"
    first = ProjectLock(path)
    second = ProjectLock(path)
    first.acquire()
    assert first.depth == 1
    second.acquire()
    assert second.depth == 2
    second.release()
    assert first.depth == 1
    first.release()
    assert path.exists(), "lock file is persistent and must not be deleted on release"


def test_lock_release_from_foreign_thread_is_rejected(tmp_path):
    lock = ProjectLock(tmp_path / "project.lock")
    lock.acquire()
    errors = []

    def release_from_other_thread():
        try:
            lock.release()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=release_from_other_thread)
    thread.start()
    thread.join()
    assert errors and isinstance(errors[0], RuntimeError)
    lock.release()


def test_threads_in_same_process_are_serialized(tmp_path):
    path = tmp_path / "project.lock"
    first_entered = threading.Event()
    allow_first_exit = threading.Event()
    second_entered = threading.Event()

    def first():
        with ProjectLock(path):
            first_entered.set()
            allow_first_exit.wait(3)

    def second():
        first_entered.wait(3)
        with ProjectLock(path, timeout=3):
            second_entered.set()

    a = threading.Thread(target=first)
    b = threading.Thread(target=second)
    a.start(); b.start()
    assert first_entered.wait(2)
    time.sleep(0.1)
    assert not second_entered.is_set()
    allow_first_exit.set()
    a.join(3); b.join(3)
    assert second_entered.is_set()


def test_lock_serializes_processes(tmp_path):
    path = str(tmp_path / "project.lock")
    ctx = multiprocessing.get_context("spawn")
    acquired = ctx.Event()
    release = ctx.Event()
    process = ctx.Process(target=_try_acquire, args=(path, acquired, release))
    process.start()
    assert acquired.wait(5)
    with pytest.raises(TimeoutError):
        ProjectLock(path, timeout=0.1).acquire()
    release.set()
    process.join(5)
    assert process.exitcode == 0


@pytest.mark.skipif(os.name != "posix", reason="POSIX symlink semantics")
def test_lock_rejects_symlink(tmp_path):
    target = tmp_path / "target.lock"
    target.touch()
    link = tmp_path / "project.lock"
    link.symlink_to(target)
    with pytest.raises(RuntimeError, match="symbolic link"):
        ProjectLock(link).acquire()


@pytest.mark.skipif(os.name != "posix", reason="hard-link count is platform-specific")
def test_lock_rejects_hardlinked_file(tmp_path):
    target = tmp_path / "target.lock"
    target.touch()
    link = tmp_path / "project.lock"
    os.link(target, link)
    with pytest.raises(RuntimeError, match="hard links"):
        ProjectLock(link).acquire()


def test_process_death_releases_os_lock(tmp_path):
    path = str(tmp_path / "project.lock")
    ctx = multiprocessing.get_context("spawn")
    acquired = ctx.Event()
    release = ctx.Event()
    process = ctx.Process(target=_try_acquire, args=(path, acquired, release))
    process.start()
    assert acquired.wait(5)
    process.terminate()
    process.join(5)
    with ProjectLock(path, timeout=2):
        pass

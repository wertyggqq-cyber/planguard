"""Crash-safe plan/protection transactions.

The backend must hold the project's ProjectLock while calling this manager.
The manager keeps the protection integrity key outside both the project and
snapshot store; journal backups contain a logical manifest only, never a key
or generation checkpoint.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from .protection import (
    _canonical_state_bytes,
    _fsync_directory,
    _get_integrity_key,
    _load_state,
    _read_generation_checkpoint,
    _safe_snapshot_path,
    _safe_snapshot_root,
    _sha256,
    _state_path,
    _storage_root,
    build_task_snapshot,
    commit_protection_state,
    ensure_protection_install,
    restore_protection_state,
    resolve_pending_write_state,
    stage_protection_state,
)


class TransactionError(RuntimeError):
    """A transaction could not safely complete."""


class PlanConflictDetected(TransactionError):
    """PLAN.txt changed outside PlanGuard while a transaction was prepared."""


class RecoveryBlocked(TransactionError):
    """The journal or disk state is ambiguous; automatic access is forbidden."""


def _canonical_json(value: dict[str, Any], omitted: str) -> bytes:
    payload = {key: item for key, item in value.items() if key != omitted}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _write_new_file(path: Path, data: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise TransactionError(f"Refusing to write through a symbolic link: {path}")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, mode)
    try:
        with os.fdopen(descriptor, "wb", closefd=True) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _atomic_signed_write(path: Path, value: dict[str, Any], key: bytes, signature_field: str) -> None:
    payload = dict(value)
    payload[signature_field] = hmac.new(
        key, _canonical_json(payload, signature_field), hashlib.sha256
    ).hexdigest()
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if path.is_symlink():
        raise RecoveryBlocked(f"Refusing to replace a symbolic link: {path}")
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=".planguard-journal-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_name = temporary.name
            temporary.write(raw)
            temporary.flush()
            os.fsync(temporary.fileno())
        # From this point until directory fsync succeeds, publication is uncertain.
        os.replace(temporary_name, path)
        temporary_name = None
        _fsync_directory(path.parent)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _read_signed(path: Path, key: bytes, signature_field: str, label: str) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise RecoveryBlocked(f"{label} is missing or is not a regular file.")
    if path.stat().st_nlink != 1:
        raise RecoveryBlocked(f"{label} has unexpected hard links.")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RecoveryBlocked(f"{label} is unreadable.") from exc
    if not isinstance(value, dict) or not isinstance(value.get(signature_field), str):
        raise RecoveryBlocked(f"{label} has invalid authentication metadata.")
    expected = hmac.new(key, _canonical_json(value, signature_field), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(value[signature_field], expected):
        raise RecoveryBlocked(f"{label} integrity check failed.")
    return value


class TransactionManager:
    """One PREPARED/COMMITTED journal for PLAN.txt and protection manifest."""

    JOURNAL_NAME = ".planguard-transaction.json"
    BLOCKED_NAME = ".planguard-blocked.json"

    def __init__(
        self,
        project: Path | str,
        plan_path: Path | str,
        storage_dir: Path | str | None,
        integrity_key_file: Path | str,
    ) -> None:
        self.project = Path(project).expanduser().resolve()
        self.plan_path = Path(plan_path).expanduser().resolve()
        self.storage_dir = storage_dir
        self.store_root = _storage_root(self.project, storage_dir)
        self.key_file = Path(integrity_key_file).expanduser()
        if not self.key_file.is_absolute():
            raise ValueError("Protection integrity key path must be absolute.")
        self.journal_path = self.store_root / self.JOURNAL_NAME
        self.blocked_path = self.store_root / self.BLOCKED_NAME
        self.manifest_path = _state_path(self.project, storage_dir)

    def _key(self, *, create: bool = False) -> bytes:
        return _get_integrity_key(
            self.project, self.storage_dir, self.key_file, create=create
        )

    def _write_blocked(self, reason: str, txn_id: str | None) -> None:
        key = self._key(create=False)
        self.store_root.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": 1,
            "reason": str(reason),
            "txn_id": txn_id,
            "created_at": int(time.time()),
        }
        _atomic_signed_write(self.blocked_path, payload, key, "blocked_hmac")

    def _raise_blocked(self, reason: str, txn_id: str | None = None) -> None:
        try:
            self._write_blocked(reason, txn_id)
        except Exception as exc:
            raise RecoveryBlocked(f"{reason}; persistent block marker could not be written: {exc}") from exc
        raise RecoveryBlocked(reason)

    def _check_blocked(self, key: bytes) -> None:
        if not self.blocked_path.exists():
            return
        _read_signed(self.blocked_path, key, "blocked_hmac", "Persistent project block")
        raise RecoveryBlocked("This project is persistently blocked pending explicit resolution.")

    def _read_journal(self, key: bytes) -> dict[str, Any]:
        journal = _read_signed(self.journal_path, key, "journal_hmac", "Transaction journal")
        if (
            journal.get("schema") != 1
            or journal.get("state") not in {"PREPARED", "COMMITTED"}
            or not isinstance(journal.get("txn_id"), str)
            or len(journal["txn_id"]) != 32
        ):
            raise RecoveryBlocked("Transaction journal schema is invalid.")
        plan = journal.get("plan")
        protection = journal.get("protection")
        if not isinstance(plan, dict) or not isinstance(protection, dict):
            raise RecoveryBlocked("Transaction journal is missing plan/protection references.")
        if plan.get("dir_realpath") != str(self.plan_path.parent.resolve()):
            raise RecoveryBlocked("Transaction journal plan directory does not match the selected project.")
        if plan.get("target_name") != self.plan_path.name:
            raise RecoveryBlocked("Transaction journal target does not match the selected plan.")
        for field in ("backup_name", "staging_name"):
            name = plan.get(field)
            if not isinstance(name, str) or Path(name).name != name or not name.startswith(".planguard-plan-"):
                raise RecoveryBlocked("Transaction journal contains an unsafe plan artifact path.")
        if protection.get("store_realpath") != str(self.store_root.resolve()):
            raise RecoveryBlocked("Transaction journal protection store does not match.")
        rel = protection.get("manifest_backup")
        if not isinstance(rel, str) or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise RecoveryBlocked("Transaction journal manifest backup path is unsafe.")
        if not rel.startswith(f"transactions/{journal['txn_id']}/"):
            raise RecoveryBlocked("Transaction journal manifest backup is outside its transaction directory.")
        return journal

    def _write_journal(self, journal: dict[str, Any], key: bytes) -> None:
        self.store_root.mkdir(parents=True, exist_ok=True)
        _atomic_signed_write(self.journal_path, journal, key, "journal_hmac")

    def _verify_manifest_references(self, state: dict[str, Any]) -> bool:
        tasks = state.get("tasks", {})
        if not isinstance(tasks, dict):
            return False
        for record in tasks.values():
            if not isinstance(record, dict):
                return False
            try:
                root = _safe_snapshot_root(self.store_root, record.get("snapshot"))
                entries = record.get("entries", [])
                if not isinstance(entries, list):
                    return False
                for entry in entries:
                    if not isinstance(entry, dict):
                        return False
                    if entry.get("kind") == "directory":
                        continue
                    if entry.get("kind") != "file":
                        return False
                    path = _safe_snapshot_path(root, entry.get("backup", ""))
                    if not path.is_file() or path.is_symlink():
                        return False
                    if _sha256(path) != entry.get("sha256"):
                        return False
            except (OSError, ValueError, RuntimeError):
                return False
        return True

    def _verified_state(self) -> tuple[dict[str, Any], dict[str, Any], bytes]:
        state = _load_state(self.project, self.storage_dir, self.key_file)
        key = self._key(create=False)
        checkpoint = _read_generation_checkpoint(self.key_file, key)
        if checkpoint is None or not self.manifest_path.is_file():
            raise RecoveryBlocked("Authenticated protection manifest/checkpoint is missing.")
        raw = self.manifest_path.read_bytes()
        if (
            state.get("generation") != checkpoint["generation"]
            or _sha_bytes(raw) != checkpoint["manifest_sha256"]
        ):
            raise RecoveryBlocked("Protection manifest and checkpoint disagree.")
        return state, checkpoint, raw

    def recover_if_needed(self) -> None:
        """Run before every project read/write, while the project lock is held."""
        if not self.journal_path.exists() and not self.blocked_path.exists():
            marker = Path(str(self.key_file) + ".install")
            pending = self.manifest_path.with_name(".protected.pending")
            checkpoint = Path(str(self.key_file) + ".state")
            if marker.exists() or self.key_file.exists():
                ensure_protection_install(self.project, self.storage_dir, self.key_file)
            elif pending.exists() or checkpoint.exists() or self.manifest_path.exists():
                resolve_pending_write_state(self.project, self.storage_dir, self.key_file)
            return
        try:
            key = self._key(create=False)
        except Exception as exc:
            raise RecoveryBlocked("Integrity key is missing or invalid; recovery is blocked.") from exc
        self._check_blocked(key)
        if not self.journal_path.exists():
            return
        journal: dict[str, Any] | None = None
        try:
            journal = self._read_journal(key)
            # A visible journal with uncertain previous dirsync is made durable
            # before any recovery write is permitted.
            _fsync_directory(self.journal_path.parent)
            journal = self._read_journal(key)
            ensure_protection_install(self.project, self.storage_dir, self.key_file)
            self._recover_journal(journal)
        except RecoveryBlocked as exc:
            if not self.blocked_path.exists():
                txn_id = journal.get("txn_id") if journal is not None else None
                self._write_blocked(str(exc), txn_id)
            raise
        except Exception as exc:
            txn_id = journal.get("txn_id") if journal is not None else None
            self._raise_blocked(f"recovery_failed: {exc}", txn_id)

    def _safe_plan_artifact(self, name: str) -> Path:
        path = self.plan_path.parent / name
        if path.parent.resolve() != self.plan_path.parent.resolve() or path.is_symlink():
            raise RecoveryBlocked("Unsafe plan backup/staging path.")
        if path.exists():
            info = path.stat(follow_symlinks=False)
            import stat
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise RecoveryBlocked("Plan backup/staging artifact is not a unique regular file.")
        return path

    def _restore_plan_from_backup(self, journal: dict[str, Any]) -> None:
        plan = journal["plan"]
        backup = self._safe_plan_artifact(plan["backup_name"])
        if not backup.is_file() or _sha256(backup) != plan["sha256_before"]:
            raise RecoveryBlocked("Plan backup is missing or its hash is invalid.")
        temporary = self.plan_path.parent / f".planguard-plan-restore-{journal['txn_id']}.tmp"
        if temporary.exists() or temporary.is_symlink():
            raise RecoveryBlocked("Plan restore temporary path already exists.")
        data = backup.read_bytes()
        _write_new_file(temporary, data)
        if _sha256(temporary) != plan["sha256_before"]:
            raise RecoveryBlocked("Restored plan temporary file failed hash verification.")
        os.replace(temporary, self.plan_path)
        _fsync_directory(self.plan_path.parent)

    def _load_backup_state(self, journal: dict[str, Any]) -> dict[str, Any]:
        rel = journal["protection"]["manifest_backup"]
        backup = self.store_root / Path(rel)
        try:
            backup.resolve().relative_to(self.store_root.resolve())
        except ValueError as exc:
            raise RecoveryBlocked("Protection manifest backup escapes storage root.") from exc
        if backup.is_symlink() or not backup.is_file():
            raise RecoveryBlocked("Protection manifest backup is missing or unsafe.")
        raw = backup.read_bytes()
        if _sha_bytes(raw) != journal["protection"]["backup_manifest_sha256"]:
            raise RecoveryBlocked("Protection manifest backup hash mismatch.")
        try:
            state = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RecoveryBlocked("Protection manifest backup is unreadable.") from exc
        if not isinstance(state, dict) or not isinstance(state.get("tasks", {}), dict):
            raise RecoveryBlocked("Protection manifest backup has invalid logical state.")
        return state

    def _cleanup(self, journal: dict[str, Any]) -> None:
        plan = journal["plan"]
        for name in (plan["backup_name"], plan["staging_name"]):
            artifact = self._safe_plan_artifact(name)
            artifact.unlink(missing_ok=True)
        rel = journal["protection"]["manifest_backup"]
        backup = self.store_root / Path(rel)
        backup.unlink(missing_ok=True)
        tx_dir = backup.parent
        try:
            tx_dir.rmdir()
        except OSError:
            pass
        try:
            _fsync_directory(tx_dir.parent)
        except OSError:
            # The transaction directory may already have been removed.
            pass
        _fsync_directory(self.plan_path.parent)
        _fsync_directory(self.store_root)
        # Journal is removed last so an interrupted cleanup is repeatable.
        self.journal_path.unlink(missing_ok=True)
        _fsync_directory(self.journal_path.parent)

    def _recover_journal(self, journal: dict[str, Any]) -> None:
        txn_id = journal["txn_id"]
        plan = journal["plan"]
        protection = journal["protection"]
        state, checkpoint, raw_manifest = self._verified_state()
        last = state.get("last_commit")
        plan_hash = _sha_bytes(self.plan_path.read_bytes()) if self.plan_path.is_file() else None
        before = plan["sha256_before"]
        after = plan["staging_sha256"]
        generation_before = protection["checkpoint_before"]

        if journal["state"] == "COMMITTED":
            valid = (
                isinstance(last, dict)
                and last.get("txn_id") == txn_id
                and last.get("kind") == "commit"
                and last.get("generation") == checkpoint["generation"]
                and last.get("generation_before") == generation_before
                and checkpoint["generation"] == generation_before + 1
                and journal.get("committed_generation") == checkpoint["generation"]
                and journal.get("committed_plan_sha256") == after
                and last.get("plan_sha256_before") == before
                and last.get("plan_sha256_after") == after
                and plan_hash == after
                and self._verify_manifest_references(state)
            )
            if not valid:
                self._raise_blocked("committed_state_mismatch", txn_id)
            self._cleanup(journal)
            return

        if plan_hash not in {before, after}:
            self._raise_blocked("plan_conflict_detected_during_recovery", txn_id)

        current_generation = checkpoint["generation"]
        already_compensated = (
            isinstance(last, dict)
            and last.get("txn_id") == txn_id
            and last.get("kind") == "compensating"
        )
        commit_applied = (
            isinstance(last, dict)
            and last.get("txn_id") == txn_id
            and last.get("kind") == "commit"
        )

        if already_compensated:
            valid_compensation = (
                current_generation == generation_before + 2
                and last.get("generation") == current_generation
                and last.get("generation_before") == generation_before + 1
                and last.get("plan_sha256_before") == after
                and last.get("plan_sha256_after") == before
            )
            if not valid_compensation:
                self._raise_blocked("compensating_generation_or_hash_mismatch", txn_id)
        elif commit_applied:
            valid_commit = (
                current_generation == generation_before + 1
                and last.get("generation") == current_generation
                and last.get("generation_before") == generation_before
                and last.get("plan_sha256_before") == before
                and last.get("plan_sha256_after") == after
            )
            if not valid_commit:
                self._raise_blocked("prepared_commit_generation_or_hash_mismatch", txn_id)
            backup_state = self._load_backup_state(journal)
            restore_protection_state(
                self.project,
                backup_state,
                txn_id=txn_id,
                plan_sha256_before=after,
                plan_sha256_after=before,
                storage_dir=self.storage_dir,
                integrity_key_file=self.key_file,
            )
        else:
            if current_generation != generation_before:
                self._raise_blocked("unexpected_protection_generation", txn_id)
            if not isinstance(last, dict) or last.get("generation") != generation_before:
                self._raise_blocked("previous_protection_state_unproven", txn_id)
            if last.get("kind") == "genesis":
                valid_previous = (
                    generation_before == 1
                    and last.get("txn_id") is None
                    and last.get("plan_sha256_before") is None
                    and last.get("plan_sha256_after") is None
                )
            elif last.get("kind") in {"commit", "compensating"}:
                valid_previous = last.get("plan_sha256_after") == before
            else:
                valid_previous = False
            if not valid_previous:
                self._raise_blocked("previous_protection_transaction_unproven", txn_id)
            if plan_hash != before:
                self._raise_blocked("plan_changed_without_protection_commit", txn_id)

        if plan_hash == after:
            self._restore_plan_from_backup(journal)
        # Re-read after the compensating commit/plan restoration and verify
        # active references before removing the journal.
        final_state, final_checkpoint, final_raw = self._verified_state()
        expected_generation = generation_before if not (commit_applied or already_compensated) else generation_before + 2
        if final_checkpoint["generation"] != expected_generation:
            self._raise_blocked("recovery_generation_result_mismatch", txn_id)
        if self.plan_path.is_file() is False or _sha_bytes(self.plan_path.read_bytes()) != before:
            self._raise_blocked("recovered_plan_hash_mismatch", txn_id)
        if not self._verify_manifest_references(final_state):
            self._raise_blocked("recovered_snapshot_references_invalid", txn_id)
        if already_compensated and (
            not isinstance(final_state.get("last_commit"), dict)
            or final_state["last_commit"].get("kind") != "compensating"
            or final_state["last_commit"].get("txn_id") != txn_id
        ):
            self._raise_blocked("compensating_record_mismatch", txn_id)
        self._cleanup(journal)

    def _prepare_plan_files(self, txn_id: str, old_bytes: bytes, new_bytes: bytes) -> tuple[str, str]:
        backup_name = f".planguard-plan-{txn_id}.bak"
        staging_name = f".planguard-plan-{txn_id}.tmp"
        backup = self.plan_path.parent / backup_name
        staging = self.plan_path.parent / staging_name
        try:
            _write_new_file(backup, old_bytes)
            _write_new_file(staging, new_bytes)
            if _sha_bytes(backup.read_bytes()) != _sha_bytes(old_bytes):
                raise TransactionError("Plan backup verification failed.")
            if _sha_bytes(staging.read_bytes()) != _sha_bytes(new_bytes):
                raise TransactionError("Plan staging verification failed.")
            _fsync_directory(self.plan_path.parent)
            return backup_name, staging_name
        except Exception:
            backup.unlink(missing_ok=True)
            staging.unlink(missing_ok=True)
            _fsync_directory(self.plan_path.parent)
            raise

    def save_plan(
        self,
        content: str,
        newly_completed: list[dict[str, Any]],
        reopened: list[dict[str, Any]],
        *,
        expected_plan_sha256: str,
    ) -> dict[str, Any]:
        """Run one atomic logical plan/protection transaction."""
        ensure_protection_install(self.project, self.storage_dir, self.key_file)
        self.recover_if_needed()
        if not self.plan_path.is_file() or self.plan_path.is_symlink():
            raise FileNotFoundError("The selected PLAN.txt must be a regular file.")
        old_bytes = self.plan_path.read_bytes()
        before_hash = _sha_bytes(old_bytes)
        if before_hash != expected_plan_sha256:
            raise PlanConflictDetected("PLAN.txt changed before transaction preparation.")
        new_bytes = content.encode("utf-8")
        after_hash = _sha_bytes(new_bytes)
        txn_id = uuid.uuid4().hex

        snapshots: dict[str, dict[str, Any]] = {}
        for task in newly_completed:
            snapshot = build_task_snapshot(
                self.project, task, storage_dir=self.storage_dir,
                integrity_key_file=self.key_file,
            )
            if snapshot is not None:
                snapshots[str(task["id"])] = snapshot

        state_before, checkpoint, _ = self._verified_state()
        candidate = stage_protection_state(
            self.project,
            snapshots,
            {str(task["id"]) for task in reopened},
            storage_dir=self.storage_dir,
            integrity_key_file=self.key_file,
        )
        # The backup is a signed logical manifest only. Key and external
        # generation checkpoint are deliberately excluded.
        raw_manifest = self.manifest_path.read_bytes()
        backup_rel = f"transactions/{txn_id}/manifest.backup"
        backup_manifest_path = self.store_root / Path(backup_rel)
        backup_manifest_path.parent.mkdir(parents=True, exist_ok=False)
        _write_new_file(backup_manifest_path, raw_manifest)
        _fsync_directory(backup_manifest_path.parent)
        _fsync_directory(backup_manifest_path.parent.parent)
        _fsync_directory(self.store_root)
        backup_name = staging_name = None
        journal_published = False
        journal: dict[str, Any] | None = None
        try:
            backup_name, staging_name = self._prepare_plan_files(txn_id, old_bytes, new_bytes)
            # Detect external edits before PREPARED; do not overwrite or rollback them.
            if _sha_bytes(self.plan_path.read_bytes()) != before_hash:
                raise PlanConflictDetected("PLAN.txt changed while transaction artifacts were prepared.")
            key = self._key(create=False)
            journal = {
                "schema": 1,
                "txn_id": txn_id,
                "state": "PREPARED",
                "plan": {
                    "dir_realpath": str(self.plan_path.parent.resolve()),
                    "target_name": self.plan_path.name,
                    "backup_name": backup_name,
                    "staging_name": staging_name,
                    "sha256_before": before_hash,
                    "staging_sha256": after_hash,
                },
                "protection": {
                    "store_realpath": str(self.store_root.resolve()),
                    "manifest_backup": backup_rel,
                    "backup_manifest_sha256": _sha_bytes(raw_manifest),
                    "checkpoint_before": int(checkpoint["generation"]),
                },
                "created_at": int(time.time()),
            }
            # From the start of replace publication, conservatively retain
            # backups even if os.replace/dirsync raises ambiguously.
            journal_published = True
            self._write_journal(journal, key)

            generation = commit_protection_state(
                self.project,
                candidate,
                txn_id=txn_id,
                generation_before=int(checkpoint["generation"]),
                plan_sha256_before=before_hash,
                plan_sha256_after=after_hash,
                storage_dir=self.storage_dir,
                integrity_key_file=self.key_file,
                seal_task_ids=set(snapshots),
            )
            # Recheck external changes immediately before replacing PLAN.txt.
            if _sha_bytes(self.plan_path.read_bytes()) != before_hash:
                self._raise_blocked("plan_conflict_detected_before_replace", txn_id)
            staging_path = self.plan_path.parent / staging_name
            if _sha_bytes(staging_path) != after_hash:
                self._raise_blocked("plan_staging_hash_mismatch", txn_id)
            os.replace(staging_path, self.plan_path)
            _fsync_directory(self.plan_path.parent)

            journal["state"] = "COMMITTED"
            journal["committed_generation"] = generation
            journal["committed_plan_sha256"] = after_hash
            self._write_journal(journal, key)
            # A durable COMMITTED record is the point of no return. Cleanup is
            # repeatable; failure leaves the journal for the next recovery gate.
            self._cleanup(journal)
            return candidate
        except Exception:
            if not journal_published:
                # A PREPARED record was never published: only local artifacts
                # may be removed; snapshots remain harmless inactive orphans.
                for name in (backup_name, staging_name):
                    if name:
                        (self.plan_path.parent / name).unlink(missing_ok=True)
                try:
                    backup_manifest_path.unlink(missing_ok=True)
                    backup_manifest_path.parent.rmdir()
                    _fsync_directory(self.store_root)
                except OSError:
                    pass
            raise

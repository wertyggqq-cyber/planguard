"""Snapshots for files and folders belonging to completed plan tasks.

The desktop app stores snapshots in its per-user application-data directory,
outside the project workspace. CLI/library callers may omit storage_dir to use
a project-local .planguard directory. Snapshots provide detection and recovery;
they do not prevent another process from writing to project files.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import ntpath
import os
import secrets
import shutil
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Any


STATE_DIR = ".planguard"
STATE_FILE = "protected.json"
IGNORED_DIRS = {".git", ".planguard", "node_modules", "__pycache__", ".venv", "venv"}


def _inside_project(project: Path, value: str) -> tuple[Path, str]:
    """Return a lexical project path and reject traversal through symlinked parents."""
    raw = str(value or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("A protected path cannot be empty.")
    project_root = project.resolve()
    candidate = Path(raw).expanduser()
    unresolved = candidate if candidate.is_absolute() else project_root / candidate
    lexical = Path(os.path.abspath(unresolved))
    try:
        relative_path = lexical.relative_to(project_root)
    except ValueError as exc:
        raise ValueError("Protected paths must stay inside the selected project folder.") from exc

    relative = relative_path.as_posix()
    if relative in {"", "."} or relative_path.parts[0] == STATE_DIR:
        raise ValueError("The project root and PlanGuard's own data cannot be protected as task paths.")

    # A final symlink is returned to the caller so validation can report it and
    # restoration can safely unlink it. A symlink in any parent component is
    # rejected because traversing it could redirect a write outside the project.
    current = project_root
    for part in relative_path.parts[:-1]:
        current = current / part
        if current.is_symlink():
            link_relative = current.relative_to(project_root).as_posix()
            raise ValueError("Protected paths cannot traverse a symbolic-link parent: " + link_relative)
    return lexical, relative


def _manifest_project_path(project: Path, value: Any) -> tuple[Path, str]:
    """Validate a path loaded from the protection manifest before using it."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("The protection manifest contains an invalid project path.")
    if "\\" in value or value.startswith("/") or ntpath.splitdrive(value)[0]:
        raise ValueError("The protection manifest contains a non-portable project path.")
    parts = value.split("/")
    if any(part in {"", ".", ".."} or part.endswith((" ", ".")) or ":" in part for part in parts):
        raise ValueError("The protection manifest contains a non-canonical project path.")
    target, relative = _inside_project(project, value)
    if relative != value:
        raise ValueError("The protection manifest contains a non-canonical project path.")
    return target, relative


def _storage_root(project: Path, storage_dir: Path | str | None = None) -> Path:
    """Resolve snapshot storage; desktop callers pass an app-data directory outside the project."""
    project = project.resolve()
    if storage_dir is None:
        root = project / STATE_DIR
        if root.is_symlink():
            raise RuntimeError("PlanGuard's project-local protection directory cannot be a symbolic link.")
        return root

    raw_root = Path(storage_dir).expanduser()
    if raw_root.is_symlink():
        raise RuntimeError("The external protection directory cannot be a symbolic link.")
    root = raw_root.resolve()
    try:
        root.relative_to(project)
    except ValueError:
        return root
    raise ValueError("Protection snapshots must be stored outside the selected project folder.")


def _state_path(project: Path, storage_dir: Path | str | None = None) -> Path:
    return _storage_root(project, storage_dir) / STATE_FILE


def _canonical_state_bytes(state: dict[str, Any]) -> bytes:
    payload = {
        key: value for key, value in state.items()
        if key not in {"integrity", "_planguard_legacy_unsealed"}
    }
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _generation_checkpoint_path(key_file: Path | str) -> Path:
    return Path(str(Path(key_file).expanduser()) + ".state")


def _verify_manifest_signature(state: dict[str, Any], key: bytes) -> None:
    signature = state.get("integrity")
    if (
        not isinstance(signature, dict)
        or signature.get("algorithm") != "hmac-sha256"
        or not isinstance(signature.get("value"), str)
    ):
        raise RuntimeError("The PlanGuard protection manifest has invalid authentication metadata.")
    expected = hmac.new(key, _canonical_state_bytes(state), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature["value"], expected):
        raise RuntimeError(
            "Protection manifest integrity check failed. Snapshot metadata may have been modified; restoration is disabled."
        )


def _fsync_file(path: Path) -> None:
    """Flush file contents before making a manifest reference durable."""
    descriptor = os.open(path, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeError("Expected a regular file for fsync: " + str(path))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _fsync_directory(directory: Path) -> None:
    if os.name != "posix":
        return
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _read_generation_checkpoint(key_file: Path | str, key: bytes) -> dict[str, Any] | None:
    path = _generation_checkpoint_path(key_file)
    if path.is_symlink():
        raise RuntimeError("The protection generation checkpoint cannot be a symbolic link.")
    if not path.exists():
        return None
    if not path.is_file():
        raise RuntimeError("The protection generation checkpoint is not a regular file.")
    if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise RuntimeError("The protection generation checkpoint permissions are too broad.")
    try:
        checkpoint = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("The protection generation checkpoint is unreadable.") from exc
    if (
        not isinstance(checkpoint, dict)
        or checkpoint.get("format_version") != 1
        or type(checkpoint.get("generation")) is not int
        or checkpoint["generation"] < 1
        or not isinstance(checkpoint.get("manifest_sha256"), str)
        or len(checkpoint["manifest_sha256"]) != 64
    ):
        raise RuntimeError("The protection generation checkpoint has an invalid format.")
    signature = checkpoint.get("integrity")
    if (
        not isinstance(signature, dict)
        or signature.get("algorithm") != "hmac-sha256"
        or not isinstance(signature.get("value"), str)
    ):
        raise RuntimeError("The protection generation checkpoint authentication metadata is invalid.")
    expected = hmac.new(key, _canonical_state_bytes(checkpoint), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature["value"], expected):
        raise RuntimeError("The protection generation checkpoint integrity check failed.")
    return checkpoint


def _write_generation_checkpoint(
    key_file: Path | str, key: bytes, generation: int, manifest_digest: str
) -> None:
    path = _generation_checkpoint_path(key_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise RuntimeError("The protection generation checkpoint cannot be a symbolic link.")
    checkpoint: dict[str, Any] = {
        "format_version": 1,
        "generation": generation,
        "manifest_sha256": manifest_digest,
    }
    checkpoint["integrity"] = {
        "algorithm": "hmac-sha256",
        "value": hmac.new(key, _canonical_state_bytes(checkpoint), hashlib.sha256).hexdigest(),
    }
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".protection-state-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_name = temporary.name
            json.dump(checkpoint, temporary, ensure_ascii=False, separators=(",", ":"))
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, path)
        if os.name == "posix":
            os.chmod(path, 0o600)
        _fsync_directory(path.parent)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _recover_pending_manifest(
    manifest_path: Path, checkpoint: dict[str, Any], key: bytes
) -> dict[str, Any] | None:
    pending_path = manifest_path.with_name(".protected.pending")
    if pending_path.is_symlink():
        raise RuntimeError("The pending protection manifest cannot be a symbolic link.")
    if not pending_path.is_file():
        return None
    try:
        pending_bytes = pending_path.read_bytes()
        if hashlib.sha256(pending_bytes).hexdigest() != checkpoint["manifest_sha256"]:
            return None
        pending_data = json.loads(pending_bytes.decode("utf-8"))
        if (
            not isinstance(pending_data, dict)
            or type(pending_data.get("format_version", 1)) is not int
            or pending_data.get("format_version", 1) not in {1, 2}
            or pending_data.get("generation") != checkpoint["generation"]
            or not isinstance(pending_data.get("tasks"), dict)
        ):
            return None
        _verify_manifest_signature(pending_data, key)
        os.replace(pending_path, manifest_path)
        _fsync_directory(manifest_path.parent)
        return pending_data
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RuntimeError):
        return None


def _get_integrity_key(
    project: Path,
    storage_dir: Path | str | None,
    key_file: Path | str | None,
    *,
    create: bool,
) -> bytes | None:
    """Read/create an HMAC key outside both the selected project and snapshot store."""
    if key_file is None:
        return None

    project_root = project.resolve()
    storage_root = _storage_root(project_root, storage_dir).resolve()
    raw_key_path = Path(key_file).expanduser()
    if not raw_key_path.is_absolute():
        raise ValueError("The protection integrity key path must be absolute.")

    parent = raw_key_path.parent
    # Passive reads must not create the application-data directory tree.
    # A missing parent means the key is absent; only an explicit create path
    # may provision directories.
    if not parent.exists():
        if not create:
            raise RuntimeError(
                "The protection integrity key is missing. Refusing to trust or restore signed snapshots."
            )
        parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix":
            os.chmod(parent, 0o700)
    if parent.is_symlink():
        raise RuntimeError("The protection integrity key directory cannot be a symbolic link.")
    lexical_parent = Path(os.path.abspath(parent))
    resolved_parent = parent.resolve()
    if os.path.normcase(str(lexical_parent)) != os.path.normcase(str(resolved_parent)):
        raise RuntimeError("The protection integrity key path cannot traverse a symbolic-link directory.")
    key_path = resolved_parent / raw_key_path.name
    if key_path.is_symlink():
        raise RuntimeError("The protection integrity key cannot be a symbolic link.")

    for forbidden_root, label in (
        (project_root, "project folder"),
        (storage_root, "snapshot storage"),
    ):
        try:
            key_path.relative_to(forbidden_root)
        except ValueError:
            continue
        raise ValueError("The protection integrity key must be outside the " + label + ".")

    if key_path.exists():
        if not key_path.is_file():
            raise RuntimeError("The protection integrity key is not a regular file.")
        if os.name == "posix":
            mode = stat.S_IMODE(key_path.stat().st_mode)
            if mode & 0o077:
                raise RuntimeError(
                    "The protection integrity key permissions are too broad; expected owner-only access."
                )
        key = key_path.read_bytes()
        if len(key) != 32:
            raise RuntimeError("The protection integrity key has an invalid length.")
        return key

    if not create:
        raise RuntimeError(
            "The protection integrity key is missing. Refusing to trust or restore signed snapshots."
        )

    key = secrets.token_bytes(32)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(key_path, flags, 0o600)
    except FileExistsError:
        return _get_integrity_key(project_root, storage_root, key_path, create=False)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(key)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            key_path.unlink()
        except OSError:
            pass
        raise
    if os.name == "posix":
        os.chmod(key_path, 0o600)
    return key


def resolve_pending_write_state(
    project: Path,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> dict[str, Any] | None:
    """Resolve the internal pending/checkpoint/manifest protocol under EX lock.

    This is the only function allowed to install or remove .protected.pending.
    _load_state is intentionally passive and refuses to read while recovery is
    needed.
    """
    project = project.resolve()
    manifest_path = _state_path(project, storage_dir)
    pending_path = manifest_path.with_name(".protected.pending")
    if manifest_path.parent.is_symlink() or manifest_path.is_symlink() or pending_path.is_symlink():
        raise RuntimeError("Protection state paths cannot be symbolic links.")
    if integrity_key_file is None:
        if pending_path.exists():
            raise RuntimeError("recovery_blocked: pending protection state has no verification key.")
        if manifest_path.exists():
            return None
        return None

    key_path = Path(integrity_key_file).expanduser()
    checkpoint_path = _generation_checkpoint_path(key_path)
    if pending_path.exists() and not pending_path.is_file():
        raise RuntimeError("recovery_blocked: pending protection state is not a regular file.")

    key: bytes | None = None
    checkpoint: dict[str, Any] | None = None
    if key_path.exists():
        key = _get_integrity_key(project, storage_dir, key_path, create=False)
        checkpoint = _read_generation_checkpoint(key_path, key)
        if checkpoint is not None:
            _fsync_directory(checkpoint_path.parent)
    elif checkpoint_path.exists() or pending_path.exists() or manifest_path.exists():
        # Legacy unsigned manifests may be inspected only when no key has ever
        # been provisioned; pending writes cannot be safely resolved without it.
        if pending_path.exists() or checkpoint_path.exists():
            raise RuntimeError("protection_state_lost: integrity key is missing.")
        return None

    if not pending_path.exists():
        if checkpoint_path.exists():
            if not manifest_path.is_file() or key is None or checkpoint is None:
                raise RuntimeError("recovery_blocked: authenticated manifest is missing.")
            raw_manifest = manifest_path.read_bytes()
            try:
                current = json.loads(raw_manifest.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise RuntimeError("recovery_blocked: manifest is unreadable.") from exc
            _verify_manifest_signature(current, key)
            if (
                current.get("generation") != checkpoint["generation"]
                or hashlib.sha256(raw_manifest).hexdigest() != checkpoint["manifest_sha256"]
            ):
                raise RuntimeError("recovery_blocked: manifest does not match checkpoint.")
            _fsync_directory(manifest_path.parent)
            _fsync_directory(checkpoint_path.parent)
            return current
        return None

    if key is None:
        raise RuntimeError("recovery_blocked: pending protection state has no key.")
    try:
        pending_bytes = pending_path.read_bytes()
        pending = json.loads(pending_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("recovery_blocked: pending protection state is unreadable.") from exc
    if (
        not isinstance(pending, dict)
        or type(pending.get("generation")) is not int
        or pending["generation"] < 1
        or not isinstance(pending.get("tasks"), dict)
    ):
        raise RuntimeError("recovery_blocked: pending protection state has an invalid schema.")
    _verify_manifest_signature(pending, key)
    pending_digest = hashlib.sha256(pending_bytes).hexdigest()
    pending_generation = pending["generation"]

    if checkpoint is None:
        marker_path = _install_marker_path(key_path)
        marker = _read_install_marker(marker_path) if marker_path.exists() else None
        if (
            marker is None
            or marker.get("state") != "IN_PROGRESS"
            or pending_generation != 1
            or pending.get("last_commit", {}).get("kind") != "genesis"
        ):
            raise RuntimeError("recovery_blocked: pending state cannot initialize a checkpoint.")
        _write_generation_checkpoint(key_path, key, 1, pending_digest)
        _fsync_directory(checkpoint_path.parent)
        os.replace(pending_path, manifest_path)
        _fsync_directory(manifest_path.parent)
        return pending

    manifest: dict[str, Any] | None = None
    manifest_digest: str | None = None
    manifest_generation: int | None = None
    if manifest_path.is_file():
        manifest_bytes = manifest_path.read_bytes()
        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("recovery_blocked: current manifest is unreadable.") from exc
        _verify_manifest_signature(manifest, key)
        manifest_digest = hashlib.sha256(manifest_bytes).hexdigest()
        manifest_generation = manifest.get("generation")

    # W1: the external checkpoint still identifies the old manifest. Pending
    # is authenticated but was never committed; discard it and retain G.
    if (
        manifest is not None
        and manifest_generation == checkpoint["generation"]
        and manifest_digest == checkpoint["manifest_sha256"]
        and pending_generation == checkpoint["generation"] + 1
    ):
        pending_path.unlink()
        _fsync_directory(manifest_path.parent)
        return manifest

    # W3: the manifest already matches the checkpoint; a leftover pending
    # file is stale. At the same generation it must be byte-identical.
    if (
        manifest is not None
        and manifest_generation == checkpoint["generation"]
        and manifest_digest == checkpoint["manifest_sha256"]
        and pending_generation <= checkpoint["generation"]
    ):
        if pending_generation == checkpoint["generation"] and pending_digest != checkpoint["manifest_sha256"]:
            raise RuntimeError("recovery_blocked: pending digest conflicts with current checkpoint.")
        pending_path.unlink()
        _fsync_directory(manifest_path.parent)
        return manifest

    # W2: checkpoint advanced and pending is its authenticated manifest.
    if (
        manifest is None
        and pending_generation == checkpoint["generation"] == 1
        and pending_digest == checkpoint["manifest_sha256"]
        and pending.get("last_commit", {}).get("kind") == "genesis"
    ):
        marker_path = _install_marker_path(key_path)
        marker = _read_install_marker(marker_path) if marker_path.exists() else None
        if marker is None or marker.get("state") != "IN_PROGRESS":
            raise RuntimeError("recovery_blocked: missing manifest is not an active genesis bootstrap.")
        os.replace(pending_path, manifest_path)
        _fsync_directory(manifest_path.parent)
        return pending

    if (
        manifest is not None
        and pending_generation == checkpoint["generation"]
        and pending_digest == checkpoint["manifest_sha256"]
        and manifest_generation == checkpoint["generation"] - 1
    ):
        os.replace(pending_path, manifest_path)
        _fsync_directory(manifest_path.parent)
        return pending

    raise RuntimeError("recovery_blocked: unexpected pending/manifest/checkpoint combination.")


def _manifest_untrusted_tasks(state: dict[str, Any]) -> set[str]:
    tasks = state.get("tasks", {})
    if not isinstance(tasks, dict):
        raise RuntimeError("The PlanGuard protection manifest has an invalid task map.")
    if state.get("_planguard_legacy_unsealed"):
        return {str(task_id) for task_id in tasks}
    value = state.get("untrusted_tasks", [])
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise RuntimeError("The PlanGuard protection manifest has an invalid untrusted-task list.")
    untrusted = set(value)
    if not untrusted.issubset({str(task_id) for task_id in tasks}):
        raise RuntimeError("The PlanGuard protection manifest references unknown untrusted tasks.")
    return untrusted


def _manifest_baseline_replaced_tasks(state: dict[str, Any]) -> set[str]:
    value = state.get("baseline_replaced_tasks", [])
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise RuntimeError("The PlanGuard protection manifest has an invalid baseline-replaced task list.")
    replaced = set(value)
    if not replaced.issubset(_manifest_untrusted_tasks(state)):
        raise RuntimeError("The PlanGuard protection manifest marks a trusted task as baseline-replaced.")
    return replaced


def _safe_snapshot_root(storage_root: Path, snapshot_value: Any) -> Path:
    if (
        not isinstance(snapshot_value, str)
        or not snapshot_value
        or "\\" in snapshot_value
        or ntpath.splitdrive(snapshot_value)[0]
        or snapshot_value.startswith("/")
    ):
        raise ValueError("The saved snapshot path is invalid.")
    relative = Path(snapshot_value)
    if (
        relative.is_absolute()
        or any(part in {"", ".", ".."} for part in relative.parts)
        or not relative.parts
        or relative.parts[0] != "snapshots"
    ):
        raise ValueError("The saved snapshot path is invalid.")
    root = storage_root
    for part in relative.parts:
        root = root / part
        if root.is_symlink():
            raise RuntimeError("The saved snapshot contains a symbolic link.")
    try:
        root.resolve().relative_to(storage_root.resolve())
    except ValueError as exc:
        raise ValueError("The saved snapshot is outside PlanGuard's protection storage.") from exc
    return root


def _safe_snapshot_path(snapshot_root: Path, value: Any) -> Path:
    if not isinstance(value, (str, Path)):
        raise ValueError("The requested backup path is invalid.")
    raw = value.as_posix() if isinstance(value, Path) else value
    if (
        not raw
        or "\\" in raw
        or raw.startswith("/")
        or ntpath.splitdrive(raw)[0]
    ):
        raise ValueError("The requested backup path is invalid.")
    relative = Path(raw)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("The requested backup path is invalid.")
    candidate = snapshot_root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise RuntimeError("The saved snapshot contains a symbolic link: " + raw)
    try:
        candidate.resolve().relative_to(snapshot_root.resolve())
    except ValueError as exc:
        raise ValueError("The requested backup path is outside the saved snapshot.") from exc
    return candidate


def _load_state(
    project: Path,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> dict[str, Any]:
    """Passively read an already recovered and authenticated protection state.

    This function never installs/removes pending files, rewrites manifests, or
    deletes keys. Call resolve_pending_write_state under the project lock first.
    """
    path = _state_path(project, storage_dir)
    pending_path = path.with_name(".protected.pending")
    if path.parent.is_symlink() or path.is_symlink() or pending_path.is_symlink():
        raise RuntimeError("PlanGuard's protection storage cannot contain symbolic links.")
    if pending_path.exists():
        raise RuntimeError("Protection pending state exists; recovery must run before reading.")

    if not path.is_file():
        if integrity_key_file is not None:
            checkpoint_path = _generation_checkpoint_path(integrity_key_file)
            if checkpoint_path.is_symlink():
                raise RuntimeError("The protection generation checkpoint cannot be a symbolic link.")
            if checkpoint_path.exists():
                raise RuntimeError(
                    "The authenticated protection manifest is missing while its checkpoint exists."
                )
            marker_path = _install_marker_path(integrity_key_file)
            if marker_path.exists():
                marker = _read_install_marker(marker_path)
                if marker.get("state") == "COMPLETE":
                    raise RuntimeError("protection_state_lost: completed install has no manifest/checkpoint.")
                raise RuntimeError("Protection bootstrap recovery is required before reading.")
            try:
                _get_integrity_key(project, storage_dir, integrity_key_file, create=False)
            except RuntimeError as exc:
                if "integrity key is missing" in str(exc):
                    return {"tasks": {}}
                raise
            # A key without an authenticated state is never deleted by a read.
            return {"tasks": {}}
        return {"tasks": {}}

    try:
        manifest_bytes = path.read_bytes()
        data = json.loads(manifest_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("The PlanGuard protection manifest is unreadable.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("tasks", {}), dict):
        raise RuntimeError("The PlanGuard protection manifest has an invalid format.")
    data.setdefault("tasks", {})
    format_version = data.get("format_version", 1)
    if type(format_version) is not int or format_version not in {1, 2}:
        raise RuntimeError("The PlanGuard protection manifest uses an unsupported format version.")

    signature = data.get("integrity")
    if signature is None:
        if integrity_key_file is not None:
            try:
                _get_integrity_key(project, storage_dir, integrity_key_file, create=False)
            except RuntimeError as exc:
                if "integrity key is missing" not in str(exc):
                    raise
            else:
                raise RuntimeError(
                    "Protection manifest authentication metadata is missing while its integrity key exists."
                )
            if _generation_checkpoint_path(integrity_key_file).exists():
                raise RuntimeError(
                    "The protection generation checkpoint exists but the manifest authentication metadata is missing."
                )
            data["_planguard_legacy_unsealed"] = True
            data["untrusted_tasks"] = sorted(str(task_id) for task_id in data["tasks"])
        return data

    if integrity_key_file is None:
        raise RuntimeError(
            "This protection manifest is authenticated, but its verification key was not supplied."
        )
    key = _get_integrity_key(project, storage_dir, integrity_key_file, create=False)
    _verify_manifest_signature(data, key)
    checkpoint = _read_generation_checkpoint(integrity_key_file, key)
    if checkpoint is None:
        raise RuntimeError(
            "The authenticated protection generation checkpoint is missing. Refusing to accept a potentially replayed manifest."
        )
    current_digest = hashlib.sha256(manifest_bytes).hexdigest()
    if current_digest != checkpoint["manifest_sha256"]:
        raise RuntimeError("The authenticated protection manifest does not match its checkpoint; recovery is required.")
    if data.get("generation") != checkpoint["generation"]:
        raise RuntimeError("The authenticated protection manifest generation does not match its checkpoint.")

    _manifest_untrusted_tasks(data)
    return data


def _write_state(
    project: Path,
    state: dict[str, Any],
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
    seal_task_ids: set[str] | None = None,
) -> int | None:
    path = _state_path(project, storage_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        raise RuntimeError("PlanGuard's protection storage cannot contain symbolic links.")

    state_to_write = {
        key: value for key, value in state.items()
        if key != "_planguard_legacy_unsealed"
    }
    if not isinstance(state_to_write.get("tasks"), dict):
        raise RuntimeError("The PlanGuard protection manifest has an invalid task map.")

    if integrity_key_file is not None:
        key = _get_integrity_key(project, storage_dir, integrity_key_file, create=True)
        checkpoint = _read_generation_checkpoint(integrity_key_file, key)
        if state.get("integrity") is not None and checkpoint is None:
            raise RuntimeError(
                "Cannot update an authenticated protection manifest without its generation checkpoint."
            )
        if state.get("integrity") is None and checkpoint is not None:
            raise RuntimeError(
                "Cannot replace a missing or unauthenticated manifest while its generation checkpoint exists."
            )
        generation = (checkpoint["generation"] if checkpoint else 0) + 1
        requested_seals = {str(item) for item in (seal_task_ids or set())}
        task_ids = {str(task_id) for task_id in state_to_write["tasks"]}
        if not requested_seals.issubset(task_ids):
            raise RuntimeError("Cannot authenticate a task absent from the protection manifest.")

        if state.get("_planguard_legacy_unsealed"):
            untrusted = set(task_ids)
        else:
            untrusted = _manifest_untrusted_tasks(state)
        baseline_replaced = _manifest_baseline_replaced_tasks(state)
        untrusted.difference_update(requested_seals)
        baseline_replaced.difference_update(requested_seals)
        state_to_write["format_version"] = 2
        state_to_write["generation"] = generation
        last_commit = state_to_write.get("last_commit")
        if last_commit is not None:
            if not isinstance(last_commit, dict):
                raise RuntimeError("The protection last_commit record has an invalid format.")
            last_commit = dict(last_commit)
            last_commit["generation"] = generation
            state_to_write["last_commit"] = last_commit
        state_to_write["untrusted_tasks"] = sorted(untrusted.intersection(task_ids))
        state_to_write["baseline_replaced_tasks"] = sorted(
            baseline_replaced.intersection(untrusted).intersection(task_ids)
        )
        state_to_write.pop("integrity", None)
        signature = hmac.new(
            key, _canonical_state_bytes(state_to_write), hashlib.sha256
        ).hexdigest()
        state_to_write["integrity"] = {
            "algorithm": "hmac-sha256",
            "value": signature,
        }
    elif "integrity" in state_to_write:
        raise RuntimeError(
            "Cannot update an authenticated protection manifest without its verification key."
        )

    temporary_name = None
    try:
        if integrity_key_file is not None:
            pending_path = path.with_name(".protected.pending")
            if pending_path.is_symlink():
                raise RuntimeError("The pending protection manifest cannot be a symbolic link.")
            manifest_bytes = json.dumps(
                state_to_write, ensure_ascii=False, indent=2
            ).encode("utf-8")
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=path.parent,
                prefix=".protected-pending-", suffix=".tmp", delete=False
            ) as temporary:
                temporary_name = temporary.name
                temporary.write(manifest_bytes)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_name, pending_path)
            temporary_name = None
            # The pending manifest must be durable before its external checkpoint
            # can advance, even when the two locations are on different filesystems.
            _fsync_directory(path.parent)
            _write_generation_checkpoint(
                integrity_key_file, key, generation,
                hashlib.sha256(manifest_bytes).hexdigest(),
            )
            os.replace(pending_path, path)
            _fsync_directory(path.parent)
        else:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent,
                prefix=".protected-", suffix=".tmp", delete=False
            ) as temporary:
                temporary_name = temporary.name
                json.dump(state_to_write, temporary, ensure_ascii=False, indent=2)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_name, path)
            _fsync_directory(path.parent)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)
    return generation if integrity_key_file is not None else None


def _install_marker_path(key_file: Path | str) -> Path:
    return Path(str(Path(key_file).expanduser()) + ".install")


def _marker_signing_bytes(marker: dict[str, Any]) -> bytes:
    payload = {key: value for key, value in marker.items() if key != "marker_hmac"}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _write_install_marker(
    marker_path: Path,
    marker: dict[str, Any],
    key: bytes | None,
    *,
    no_replace: bool = False,
) -> None:
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    if marker_path.is_symlink():
        raise RuntimeError("The protection install marker cannot be a symbolic link.")
    payload = dict(marker)
    if key is not None:
        payload["marker_hmac"] = hmac.new(
            key, _marker_signing_bytes(payload), hashlib.sha256
        ).hexdigest()
    else:
        payload["marker_hmac"] = None
    marker["marker_hmac"] = payload["marker_hmac"]
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=marker_path.parent,
            prefix=".install-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_name = temporary.name
            temporary.write(raw)
            temporary.flush()
            os.fsync(temporary.fileno())
        if no_replace:
            try:
                os.link(temporary_name, marker_path)
            except FileExistsError:
                raise RuntimeError("The protection install marker already exists.")
            except OSError as exc:
                raise RuntimeError("Atomic no-overwrite marker installation is unavailable.") from exc
            os.unlink(temporary_name)
            temporary_name = None
        else:
            os.replace(temporary_name, marker_path)
            temporary_name = None
        if os.name == "posix":
            os.chmod(marker_path, 0o600)
        _fsync_directory(marker_path.parent)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _read_install_marker(marker_path: Path) -> dict[str, Any]:
    if marker_path.is_symlink():
        raise RuntimeError("The protection install marker cannot be a symbolic link.")
    if not marker_path.is_file():
        raise RuntimeError("The protection install marker is missing.")
    try:
        data = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("The protection install marker is unreadable.") from exc
    if (
        not isinstance(data, dict)
        or data.get("schema") != 1
        or data.get("state") not in {"IN_PROGRESS", "COMPLETE"}
        or not isinstance(data.get("install_id"), str)
        or not data.get("install_id")
        or not isinstance(data.get("key_temp_name"), str)
        or Path(data["key_temp_name"]).name != data["key_temp_name"]
        or data["key_temp_name"] in {"", ".", ".."}
    ):
        raise RuntimeError("The protection install marker has an invalid format.")
    return data


def _verify_install_marker(marker: dict[str, Any], key: bytes) -> None:
    fingerprint = hashlib.sha256(key).hexdigest()
    if marker.get("key_fingerprint") != fingerprint:
        raise RuntimeError("Protection key fingerprint does not match the install marker.")
    signature = marker.get("marker_hmac")
    if not isinstance(signature, str):
        raise RuntimeError("Protection install marker authentication is missing.")
    expected = hmac.new(key, _marker_signing_bytes(marker), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise RuntimeError("Protection install marker integrity check failed.")


def _read_legacy_manifest_for_bootstrap(
    manifest_path: Path,
    checkpoint_path: Path,
) -> dict[str, Any]:
    if checkpoint_path.exists():
        raise RuntimeError("protection_state_lost: checkpoint exists without an authenticated install marker.")
    if not manifest_path.exists():
        return {"tasks": {}}
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise RuntimeError("The legacy protection manifest is not a regular file.")
    try:
        state = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("The legacy protection manifest is unreadable.") from exc
    if not isinstance(state, dict) or not isinstance(state.get("tasks", {}), dict):
        raise RuntimeError("The legacy protection manifest has an invalid format.")
    if state.get("integrity") is not None:
        raise RuntimeError("protection_state_lost: authenticated manifest has no install marker/checkpoint.")
    state["_planguard_legacy_unsealed"] = True
    state["untrusted_tasks"] = sorted(str(task_id) for task_id in state.get("tasks", {}))
    return state


def ensure_protection_install(
    project: Path,
    storage_dir: Path | str | None,
    integrity_key_file: Path | str,
) -> dict[str, Any]:
    """Bootstrap or verify the authenticated protection installation.

    Callers must hold the project's exclusive lock. The marker is written
    before a new key is installed, and a key is never silently replaced.
    """
    project = project.resolve()
    key_path = Path(integrity_key_file).expanduser()
    if not key_path.is_absolute():
        raise ValueError("The protection integrity key path must be absolute.")
    marker_path = _install_marker_path(key_path)
    checkpoint_path = _generation_checkpoint_path(key_path)
    manifest_path = _state_path(project, storage_dir)
    pending_path = manifest_path.with_name(".protected.pending")
    key_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if key_path.parent.is_symlink() or key_path.is_symlink():
        raise RuntimeError("Protection key path cannot contain symbolic links.")
    if os.name == "posix":
        os.chmod(key_path.parent, 0o700)

    if marker_path.exists():
        marker = _read_install_marker(marker_path)
    else:
        # Legacy authenticated installations can be adopted only after their
        # existing key, manifest and checkpoint have independently verified.
        if key_path.exists() and checkpoint_path.exists() and manifest_path.exists():
            key = _get_integrity_key(project, storage_dir, key_path, create=False)
            resolve_pending_write_state(project, storage_dir, key_path)
            state = _load_state(project, storage_dir, key_path)
            marker = {
                "schema": 1, "state": "COMPLETE", "install_id": uuid.uuid4().hex,
                "key_temp_name": ".key-install-" + uuid.uuid4().hex + ".tmp",
                "key_fingerprint": hashlib.sha256(key).hexdigest(),
                "created_at": str(int(__import__("time").time())),
            }
            _write_install_marker(marker_path, marker, key, no_replace=True)
            _fsync_directory(marker_path.parent)
            return state
        if checkpoint_path.exists() and not key_path.exists():
            raise RuntimeError("protection_state_lost: integrity key is missing while checkpoint exists.")
        if key_path.exists() and not checkpoint_path.exists() and not manifest_path.exists():
            raise RuntimeError("protection_state_lost: integrity key exists without its installation marker or state.")
        if manifest_path.exists():
            initial_state = _read_legacy_manifest_for_bootstrap(manifest_path, checkpoint_path)
        else:
            initial_state = {"tasks": {}}
        install_id = uuid.uuid4().hex
        marker = {
            "schema": 1,
            "state": "IN_PROGRESS",
            "install_id": install_id,
            "key_temp_name": ".key-install-" + install_id + ".tmp",
            "key_fingerprint": None,
            "created_at": str(int(__import__("time").time())),
        }
        if key_path.exists():
            existing_key = _get_integrity_key(project, storage_dir, key_path, create=False)
            marker["key_fingerprint"] = hashlib.sha256(existing_key).hexdigest()
            _write_install_marker(marker_path, marker, existing_key, no_replace=True)
        else:
            _write_install_marker(marker_path, marker, None, no_replace=True)
    if marker["state"] == "COMPLETE":
        key = _get_integrity_key(project, storage_dir, key_path, create=False)
        _verify_install_marker(marker, key)
        resolve_pending_write_state(project, storage_dir, key_path)
        checkpoint = _read_generation_checkpoint(key_path, key)
        if checkpoint is None or not manifest_path.is_file():
            raise RuntimeError("protection_state_lost: completed install is missing authenticated state.")
        state = _load_state(project, storage_dir, key_path)
        raw_manifest = manifest_path.read_bytes()
        if (
            state.get("generation") != checkpoint["generation"]
            or hashlib.sha256(raw_manifest).hexdigest() != checkpoint["manifest_sha256"]
        ):
            raise RuntimeError("Protection manifest and checkpoint disagree.")
        _fsync_directory(marker_path.parent)
        return state
    if marker["state"] != "IN_PROGRESS":
        raise RuntimeError("Protection install marker has an unsupported state.")

    temp_key_path = key_path.parent / marker["key_temp_name"]
    if marker.get("key_fingerprint") is None:
        if key_path.exists():
            raise RuntimeError("recovery_blocked: permanent key exists without marker registration.")
        if temp_key_path.exists():
            if temp_key_path.is_symlink() or not temp_key_path.is_file():
                raise RuntimeError("recovery_blocked: temporary key is not a regular file.")
            key = temp_key_path.read_bytes()
            if len(key) != 32:
                raise RuntimeError("recovery_blocked: temporary key has an invalid length.")
        else:
            key = secrets.token_bytes(32)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            if hasattr(os, "O_NOFOLLOW"):
                flags |= os.O_NOFOLLOW
            descriptor = os.open(temp_key_path, flags, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(key)
                stream.flush()
                os.fsync(stream.fileno())
            _fsync_directory(key_path.parent)
        marker["key_fingerprint"] = hashlib.sha256(key).hexdigest()
        _write_install_marker(marker_path, marker, key)
    else:
        if temp_key_path.is_symlink() or key_path.is_symlink():
            raise RuntimeError("recovery_blocked: key path is a symbolic link.")
        if key_path.exists():
            key = _get_integrity_key(project, storage_dir, key_path, create=False)
        elif temp_key_path.exists() and temp_key_path.is_file():
            key = temp_key_path.read_bytes()
            if len(key) != 32:
                raise RuntimeError("recovery_blocked: temporary key has an invalid length.")
        else:
            raise RuntimeError("recovery_blocked: registered protection key is missing.")
        _verify_install_marker(marker, key)

    _verify_install_marker(marker, key)
    if temp_key_path.exists():
        if key_path.exists():
            if not hmac.compare_digest(temp_key_path.read_bytes(), key_path.read_bytes()):
                raise RuntimeError("recovery_blocked: temporary and permanent keys disagree.")
            temp_key_path.unlink()
        else:
            try:
                os.link(temp_key_path, key_path)
                temp_key_path.unlink()
            except FileExistsError:
                existing = _get_integrity_key(project, storage_dir, key_path, create=False)
                if not hmac.compare_digest(existing, key):
                    raise RuntimeError("recovery_blocked: another key won bootstrap installation.")
                temp_key_path.unlink(missing_ok=True)
            except OSError as exc:
                raise RuntimeError("recovery_blocked: no safe no-overwrite key installation is available.") from exc
        if os.name == "posix":
            os.chmod(key_path, 0o600)
        _fsync_directory(key_path.parent)

    key = _get_integrity_key(project, storage_dir, key_path, create=False)
    _verify_install_marker(marker, key)
    resolve_pending_write_state(project, storage_dir, key_path)

    if manifest_path.is_file() and checkpoint_path.exists():
        state = _load_state(project, storage_dir, key_path)
    elif checkpoint_path.exists() and not manifest_path.exists():
        checkpoint = _read_generation_checkpoint(key_path, key)
        recovered = _recover_pending_manifest(manifest_path, checkpoint, key) if checkpoint else None
        if recovered is None:
            raise RuntimeError("recovery_blocked: authenticated manifest is missing and pending is invalid.")
        state = recovered
    elif not checkpoint_path.exists() and not manifest_path.exists() and pending_path.is_file():
        pending_bytes = pending_path.read_bytes()
        pending_state = json.loads(pending_bytes.decode("utf-8"))
        if (
            pending_state.get("generation") != 1
            or pending_state.get("last_commit", {}).get("kind") != "genesis"
        ):
            raise RuntimeError("recovery_blocked: bootstrap pending is not a generation-1 genesis.")
        _verify_manifest_signature(pending_state, key)
        _write_generation_checkpoint(
            key_path, key, 1, hashlib.sha256(pending_bytes).hexdigest()
        )
        os.replace(pending_path, manifest_path)
        _fsync_directory(manifest_path.parent)
        state = _load_state(project, storage_dir, key_path)
    else:
        # An unexpected pending file must never be overwritten during bootstrap.
        if pending_path.exists() or pending_path.is_symlink():
            raise RuntimeError("recovery_blocked: unexpected bootstrap pending state.")
        # A first install or an upgrade from an unsigned legacy manifest.
        if manifest_path.exists():
            state = _read_legacy_manifest_for_bootstrap(manifest_path, checkpoint_path)
        else:
            state = {"tasks": {}}
        state["last_commit"] = {
            "kind": "genesis", "txn_id": None, "generation": None,
            "generation_before": None, "plan_sha256_before": None,
            "plan_sha256_after": None,
        }
        _write_state(project, state, storage_dir, key_path)
        state = _load_state(project, storage_dir, key_path)

    checkpoint = _read_generation_checkpoint(key_path, key)
    if checkpoint is None or not manifest_path.is_file():
        raise RuntimeError("recovery_blocked: bootstrap did not produce an authenticated manifest.")
    manifest_bytes = manifest_path.read_bytes()
    if (
        state.get("generation") != checkpoint["generation"]
        or hashlib.sha256(manifest_bytes).hexdigest() != checkpoint["manifest_sha256"]
    ):
        raise RuntimeError("recovery_blocked: bootstrap manifest/checkpoint mismatch.")
    marker["state"] = "COMPLETE"
    _write_install_marker(marker_path, marker, key)
    _fsync_directory(marker_path.parent)
    return state


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _walk_directory(root: Path, project: Path):
    """Walk without following symlinks, but yield them so protection can flag them."""
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        traversable = []
        for name in sorted(directories):
            if name in IGNORED_DIRS:
                continue
            directory = current_path / name
            if directory.is_symlink():
                yield directory, "symlink"
            else:
                traversable.append(name)
                yield directory, "directory"
        directories[:] = traversable

        for name in sorted(filenames):
            file_path = current_path / name
            yield file_path, "symlink" if file_path.is_symlink() else "file"


def build_task_snapshot(
    project: Path, task: dict[str, Any],
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> dict[str, Any] | None:
    """Build immutable snapshot files without activating a manifest entry.

    The returned record is safe to add to a transaction's candidate manifest.
    A crash before that manifest is committed leaves only an inactive artifact.
    """
    project = project.resolve()
    declared = list(dict.fromkeys(task.get("files") or []))
    if not declared:
        return None

    targets = []
    missing = []
    for value in declared:
        target, relative = _inside_project(project, value)
        if not target.exists():
            missing.append(relative)
            continue
        if target.is_symlink():
            raise ValueError("Symbolic links cannot be protected: " + relative)
        if not (target.is_file() or target.is_dir()):
            raise ValueError("Unsupported protected path type: " + relative)
        targets.append((target, relative))

    if missing:
        raise FileNotFoundError("Cannot complete this task; required paths are missing: " + ", ".join(missing))

    snapshot_id = uuid.uuid4().hex
    safe_task_id = "".join(ch if ch.isalnum() else "_" for ch in str(task.get("id", "task")))
    storage_root = _storage_root(project, storage_dir)
    snapshot_rel = f"snapshots/{safe_task_id}/{snapshot_id}"
    snapshot_root = storage_root / snapshot_rel
    data_root = snapshot_root / "files"
    # Create a unique root; never merge into or overwrite a prior snapshot.
    snapshot_root.mkdir(parents=True, exist_ok=False)
    entries: dict[str, dict[str, str]] = {}

    for target, relative in targets:
        candidates = [(target, "directory" if target.is_dir() else "file")]
        if target.is_dir():
            candidates.extend(_walk_directory(target, project))
        for source, kind in candidates:
            rel = source.relative_to(project).as_posix()
            if kind == "symlink":
                raise ValueError("Symbolic links cannot be protected: " + rel)
            entry = {"path": rel, "kind": kind}
            if kind == "directory":
                (data_root / Path(rel)).mkdir(parents=True, exist_ok=True)
            if kind == "file":
                backup_rel = rel
                destination = data_root / Path(backup_rel)
                destination.parent.mkdir(parents=True, exist_ok=True)
                if destination.exists() or destination.is_symlink():
                    raise FileExistsError("Snapshot destination already exists: " + str(destination))
                source_hash = _sha256(source)
                shutil.copy2(source, destination)
                _fsync_file(destination)
                backup_hash = _sha256(destination)
                if source_hash != backup_hash:
                    raise RuntimeError("A protected file changed while its snapshot was being created: " + rel)
                entry["sha256"] = backup_hash
                entry["backup"] = (Path("files") / Path(backup_rel)).as_posix()
            entries[rel] = entry

    # Persist every newly created directory bottom-up before a manifest can
    # reference this snapshot. On Windows this is best-effort (directory
    # handles cannot be fsynced portably).
    directories = [p for p in snapshot_root.rglob("*") if p.is_dir()]
    for directory in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        _fsync_directory(directory)
    _fsync_directory(snapshot_root)
    task_root = snapshot_root.parent
    _fsync_directory(task_root)
    _fsync_directory(storage_root / "snapshots")
    _fsync_directory(storage_root)

    return {
        "title": str(task.get("title") or ""),
        "paths": declared,
        "snapshot": snapshot_rel,
        "entries": [entries[key] for key in sorted(entries)],
    }


def create_task_snapshot(
    project: Path, task: dict[str, Any],
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> dict[str, Any] | None:
    """Create a snapshot and immediately activate it (legacy single-operation API)."""
    snapshot = build_task_snapshot(
        project, task, storage_dir=storage_dir,
        integrity_key_file=integrity_key_file,
    )
    if snapshot is None:
        return None
    state = _load_state(project, storage_dir, integrity_key_file)
    state["tasks"][str(task["id"])] = snapshot
    _write_state(
        project, state, storage_dir, integrity_key_file,
        seal_task_ids={str(task["id"])} if integrity_key_file is not None else None,
    )
    return snapshot


def remove_task_protection_from_state(state: dict[str, Any], task_id: str) -> dict[str, Any]:
    """Return a logical manifest with one task no longer active; retain its files."""
    result = json.loads(json.dumps(state))
    task_key = str(task_id)
    if not result.get("_planguard_legacy_unsealed"):
        untrusted_before = _manifest_untrusted_tasks(result)
        baseline_replaced_before = _manifest_baseline_replaced_tasks(result)
        result["untrusted_tasks"] = sorted(untrusted_before.difference({task_key}))
        result["baseline_replaced_tasks"] = sorted(
            baseline_replaced_before.difference({task_key})
        )
    result.get("tasks", {}).pop(task_key, None)
    return result


def stage_remove_task_protection(state: dict[str, Any], task_id: str) -> dict[str, Any]:
    """Transaction-friendly alias for the pure manifest transformation."""
    return remove_task_protection_from_state(state, task_id)


def stage_protection_state(
    project: Path,
    snapshots: dict[str, dict[str, Any]],
    reopened_task_ids: set[str] | None = None,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> dict[str, Any]:
    """Build a complete candidate manifest without changing the active manifest."""
    state = _load_state(project, storage_dir, integrity_key_file)
    candidate = json.loads(json.dumps(state))
    for task_id in sorted(str(item) for item in (reopened_task_ids or set())):
        candidate = remove_task_protection_from_state(candidate, task_id)
    for task_id, snapshot in snapshots.items():
        candidate.setdefault("tasks", {})[str(task_id)] = snapshot
    return candidate


def commit_protection_state(
    project: Path,
    logical_state: dict[str, Any],
    *,
    txn_id: str,
    generation_before: int,
    plan_sha256_before: str,
    plan_sha256_after: str,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str,
    seal_task_ids: set[str] | None = None,
) -> int:
    """Commit one complete protection state and authenticate its transaction."""
    state = json.loads(json.dumps(logical_state))
    state["last_commit"] = {
        "kind": "commit",
        "txn_id": str(txn_id),
        "generation": None,
        "generation_before": int(generation_before),
        "plan_sha256_before": plan_sha256_before,
        "plan_sha256_after": plan_sha256_after,
    }
    generation = _write_state(
        project, state, storage_dir, integrity_key_file,
        seal_task_ids=seal_task_ids,
    )
    if generation is None:
        raise RuntimeError("Transactional protection commits require an external integrity key.")
    return generation


def restore_protection_state(
    project: Path,
    logical_state: dict[str, Any],
    *,
    txn_id: str,
    plan_sha256_before: str,
    plan_sha256_after: str,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str,
) -> int:
    """Restore a logical manifest with a new monotonic compensating generation."""
    key = _get_integrity_key(project, storage_dir, integrity_key_file, create=False)
    checkpoint = _read_generation_checkpoint(integrity_key_file, key)
    if checkpoint is None:
        raise RuntimeError("Cannot compensate protection state without an authenticated checkpoint.")
    state = json.loads(json.dumps(logical_state))
    # Keep the prior authentication marker so _write_state can prove this is
    # an authenticated state transition; it replaces the signature below.
    state["last_commit"] = {
        "kind": "compensating",
        "txn_id": str(txn_id),
        "generation": None,
        "generation_before": int(checkpoint["generation"]),
        "plan_sha256_before": plan_sha256_before,
        "plan_sha256_after": plan_sha256_after,
    }
    generation = _write_state(project, state, storage_dir, integrity_key_file)
    if generation is None:
        raise RuntimeError("Compensating protection commits require an external integrity key.")
    return generation


def ensure_task_snapshots(
    project: Path, tasks: list[dict[str, Any]],
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Read-only check for completed-task baselines.

    Manifest changes (stale entry removal, trust changes and new baselines)
    belong to the transaction Service Layer, never to validation.
    """
    state = _load_state(project, storage_dir, integrity_key_file)
    saved_tasks = state.get("tasks", {})
    untrusted_tasks = _manifest_untrusted_tasks(state)
    baseline_replaced_tasks = _manifest_baseline_replaced_tasks(state)
    done_ids = {str(task.get("id")) for task in tasks if task.get("done")}
    issues: list[dict[str, Any]] = []

    for task in tasks:
        if not task.get("done"):
            continue
        task_id = str(task.get("id", ""))
        declared = list(dict.fromkeys(task.get("files") or []))
        if not declared or task_id in untrusted_tasks:
            continue

        current = saved_tasks.get(task_id)
        title = str(task.get("title") or "")
        if current is None:
            missing = []
            for value in declared:
                try:
                    target, relative = _inside_project(project.resolve(), value)
                except ValueError:
                    missing.append(str(value))
                    continue
                if not target.exists() or target.is_symlink():
                    missing.append(relative)
            if missing:
                issues.append({
                    "level": "warning",
                    "code": "completed_task_snapshot_missing",
                    "message": "",
                    "file": missing[0],
                    "missing_paths": missing,
                    "task_id": task_id,
                    "task_title": title,
                    "restore_available": False,
                    "kind": "file",
                })
            else:
                issues.append({
                    "level": "warning",
                    "code": "protection_baseline_missing",
                    "message": "",
                    "file": declared[0],
                    "missing_paths": [],
                    "task_id": task_id,
                    "task_title": title,
                    "restore_available": False,
                    "kind": "manifest",
                })
            continue

        if (
            isinstance(current, dict)
            and current.get("title") == title
            and current.get("paths") == declared
        ):
            continue

        issues.append({
            "level": "warning",
            "code": (
                "protection_baseline_replaced"
                if task_id in baseline_replaced_tasks
                else "protection_manifest_untrusted"
            ),
            "message": "Completed task definition differs from its stored protection baseline.",
            "file": declared[0],
            "missing_paths": [],
            "task_id": task_id,
            "task_title": title,
            "restore_available": False,
            "kind": "manifest",
        })

    # Entries for tasks no longer completed are intentionally left untouched
    # here; the save-plan transaction removes them together with the plan edit.
    _ = done_ids
    return issues


def remove_task_protection(
    project: Path, task_id: str, storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> None:
    """Stop monitoring a task that was reopened; keep old snapshot files as history."""
    state = _load_state(project, storage_dir, integrity_key_file)
    task_key = str(task_id)
    if not state.get("_planguard_legacy_unsealed"):
        untrusted_before = _manifest_untrusted_tasks(state)
        baseline_replaced_before = _manifest_baseline_replaced_tasks(state)
        state["untrusted_tasks"] = sorted(untrusted_before.difference({task_key}))
        state["baseline_replaced_tasks"] = sorted(
            baseline_replaced_before.difference({task_key})
        )
    state.get("tasks", {}).pop(task_key, None)
    _write_state(project, state, storage_dir, integrity_key_file)


def validate_protected_paths(
    project: Path, tasks: list[dict[str, Any]], storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Report missing, modified, or newly added paths under completed task snapshots."""
    project = project.resolve()
    state = _load_state(project, storage_dir, integrity_key_file)
    done_ids = {str(task.get("id")) for task in tasks if task.get("done")}
    issues: list[dict[str, Any]] = []
    untrusted_tasks = _manifest_untrusted_tasks(state)
    baseline_replaced_tasks = _manifest_baseline_replaced_tasks(state)
    for untrusted_task_id in sorted(untrusted_tasks):
        record = state.get("tasks", {}).get(untrusted_task_id, {})
        issues.append({
            "level": "warning",
            "code": (
                "protection_baseline_replaced"
                if untrusted_task_id in baseline_replaced_tasks
                else "protection_manifest_untrusted"
            ),
            "message": "",
            "file": "",
            "task_id": untrusted_task_id,
            "task_title": record.get("title", "") if isinstance(record, dict) else "",
            "restore_available": False,
            "kind": "manifest",
        })

    reported_parent_symlinks: set[str] = set()
    for task_id, record in state.get("tasks", {}).items():
        if task_id not in done_ids:
            continue
        raw_entries = record.get("entries", []) if isinstance(record, dict) else None
        if not isinstance(raw_entries, list):
            issues.append({
                "level": "error", "code": "protection_manifest_invalid",
                "file": "", "task_id": task_id, "task_title": "",
                "restore_available": False, "kind": "manifest",
            })
            continue

        entries = []
        for raw_entry in raw_entries:
            if not isinstance(raw_entry, dict) or raw_entry.get("kind") not in {"file", "directory"}:
                issues.append({
                    "level": "error", "code": "protection_manifest_invalid",
                    "file": "", "task_id": task_id,
                    "task_title": record.get("title", "") if isinstance(record, dict) else "",
                    "restore_available": False, "kind": "manifest",
                })
                continue
            try:
                _target, safe_relative = _manifest_project_path(project, raw_entry.get("path"))
            except (TypeError, ValueError) as exc:
                message = str(exc)
                if "symbolic-link parent" in message:
                    marker = message.rsplit(": ", 1)[-1]
                    if marker not in reported_parent_symlinks:
                        reported_parent_symlinks.add(marker)
                        issues.append({
                            "level": "error", "code": "protected_parent_symlink",
                            "file": marker, "task_id": task_id,
                            "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "directory",
                        })
                else:
                    issues.append({
                        "level": "error", "code": "protection_manifest_invalid_path",
                        "file": "", "task_id": task_id,
                        "task_title": record.get("title", ""),
                        "restore_available": False, "kind": raw_entry.get("kind", "manifest"),
                    })
                continue
            entries.append({**raw_entry, "path": safe_relative})

        missing_directories = set()
        directory_roots = [entry["path"] for entry in entries if entry.get("kind") == "directory"]

        for entry in entries:
            relative = entry["path"]
            kind = entry.get("kind")
            try:
                target, _ = _manifest_project_path(project, relative)
            except ValueError as exc:
                message = str(exc)
                marker = message.rsplit(": ", 1)[-1]
                if "symbolic-link parent" in message and marker not in reported_parent_symlinks:
                    reported_parent_symlinks.add(marker)
                    issues.append({
                        "level": "error", "code": "protected_parent_symlink",
                        "file": marker, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "directory",
                    })
                continue

            if target.is_symlink():
                issues.append({
                    "level": "error", "code": "protected_path_replaced_by_symlink",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": kind or "file",
                })
                continue
            if kind == "directory":
                if any(relative.startswith(folder.rstrip("/") + "/") for folder in missing_directories):
                    continue
                if not target.is_dir():
                    missing_directories.add(relative)
                    issues.append({
                        "level": "error", "code": "protected_folder_deleted",
                        "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": True, "kind": "directory",
                    })
                continue

            if any(relative.startswith(folder.rstrip("/") + "/") for folder in missing_directories):
                continue
            if not target.is_file():
                issues.append({
                    "level": "error", "code": "protected_file_deleted",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": "file",
                })
            elif _sha256(target) != entry.get("sha256"):
                issues.append({
                    "level": "warning", "code": "protected_file_modified",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": "file",
                })

        expected_files = {
            entry["path"] for entry in entries if entry.get("kind") == "file"
        }
        expected_directories = {
            entry["path"] for entry in entries if entry.get("kind") == "directory"
        }
        seen_added_files = set()
        seen_added_directories = set()
        for folder in directory_roots:
            folder_path = project / Path(folder)
            if not folder_path.is_dir() or folder_path.is_symlink():
                continue
            for source, kind in _walk_directory(folder_path, project):
                relative = source.relative_to(project).as_posix()
                if kind == "symlink":
                    if relative not in expected_files and relative not in expected_directories:
                        issues.append({
                            "level": "warning", "code": "protected_symlink_added",
                            "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "symlink",
                        })
                    continue
                if kind == "directory":
                    if (
                        relative not in expected_directories
                        and relative not in seen_added_directories
                        and not any(relative.startswith(parent + "/") for parent in seen_added_directories)
                    ):
                        seen_added_directories.add(relative)
                        issues.append({
                            "level": "warning", "code": "protected_folder_added",
                            "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "directory",
                        })
                    continue
                if (
                    relative not in expected_files
                    and relative not in seen_added_files
                    and not any(relative.startswith(folder + "/") for folder in seen_added_directories)
                ):
                    seen_added_files.add(relative)
                    issues.append({
                        "level": "warning", "code": "protected_file_added",
                        "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "file",
                    })

    if integrity_key_file is not None:
        trusted_task_ids = {
            str(task_id) for task_id in state.get("tasks", {})
            if str(task_id) not in untrusted_tasks
        }
        storage_root = _storage_root(project, storage_dir)
        for trusted_task_id in sorted(trusted_task_ids):
            record = state["tasks"].get(trusted_task_id)
            if not isinstance(record, dict) or not isinstance(record.get("entries"), list):
                continue
            try:
                snapshot_root = _safe_snapshot_root(storage_root, record.get("snapshot"))
                if not snapshot_root.is_dir():
                    raise FileNotFoundError("The snapshot directory is missing.")
            except (OSError, ValueError, RuntimeError):
                issues.append({
                    "level": "error", "code": "protection_snapshot_store_invalid",
                    "file": "", "task_id": trusted_task_id,
                    "task_title": record.get("title", "") if isinstance(record, dict) else "",
                    "restore_available": False, "kind": "manifest",
                })
                continue

            for entry in record.get("entries", []):
                if not isinstance(entry, dict) or entry.get("kind") not in {"file", "directory"}:
                    continue
                relative = str(entry.get("path") or "")
                expected_backup = (Path("files") / Path(relative)).as_posix()
                if entry.get("kind") == "directory":
                    try:
                        backup_directory = _safe_snapshot_path(snapshot_root, expected_backup)
                        directory_valid = backup_directory.is_dir() and not backup_directory.is_symlink()
                    except (OSError, ValueError, RuntimeError):
                        directory_valid = False
                    if not directory_valid:
                        issues.append({
                            "level": "error", "code": "protection_backup_directory_missing",
                            "file": relative, "task_id": trusted_task_id,
                            "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "directory",
                        })
                    continue
                if entry.get("backup") != expected_backup:
                    issues.append({
                        "level": "error", "code": "protection_backup_path_invalid",
                        "file": relative, "task_id": trusted_task_id,
                        "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "file",
                    })
                    continue
                try:
                    backup = _safe_snapshot_path(snapshot_root, entry.get("backup"))
                    backup_valid = (
                        backup.is_file()
                        and not backup.is_symlink()
                        and _sha256(backup) == entry.get("sha256")
                    )
                except (OSError, ValueError, RuntimeError):
                    backup_valid = False
                if not backup_valid:
                    issues.append({
                        "level": "error", "code": "protection_backup_modified",
                        "file": relative, "task_id": trusted_task_id,
                        "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "file",
                    })

    for issue in issues:
        if str(issue.get("task_id", "")) in untrusted_tasks:
            issue["restore_available"] = False

    return issues


def restore_protected_path(
    project: Path, task_id: str, relative_path: str,
    storage_dir: Path | str | None = None,
    integrity_key_file: Path | str | None = None,
) -> str:
    """Restore one previously snapshotted file or folder without deleting other content."""
    project = project.resolve()
    storage_root = _storage_root(project, storage_dir)
    state = _load_state(project, storage_dir, integrity_key_file)
    record = state.get("tasks", {}).get(str(task_id))
    if not record:
        raise FileNotFoundError("No protection snapshot exists for task " + str(task_id))
    if str(task_id) in _manifest_untrusted_tasks(state):
        raise RuntimeError(
            "This legacy snapshot is not authenticated. Re-complete the task to create a trusted snapshot before restoring it."
        )
    if not isinstance(record, dict) or not isinstance(record.get("entries"), list):
        raise RuntimeError("The protection manifest contains an invalid task snapshot.")

    target, relative = _inside_project(project, relative_path)
    validated_entries = []
    for raw_entry in record["entries"]:
        if not isinstance(raw_entry, dict) or raw_entry.get("kind") not in {"file", "directory"}:
            raise RuntimeError("The protection manifest contains an invalid snapshot entry.")
        _entry_target, safe_entry_path = _manifest_project_path(project, raw_entry.get("path"))
        validated_entries.append({**raw_entry, "path": safe_entry_path})
    entry = next((item for item in validated_entries if item.get("path") == relative), None)
    if not entry or not entry.get("backup") and entry.get("kind") != "directory":
        raise FileNotFoundError("The requested path is not present in the saved snapshot: " + relative)

    protection_root = storage_root.resolve()
    snapshot_raw = record.get("snapshot")
    if (
        not isinstance(snapshot_raw, str)
        or not snapshot_raw
        or "\\" in snapshot_raw
        or ntpath.splitdrive(snapshot_raw)[0]
        or snapshot_raw.startswith("/")
    ):
        raise ValueError("The saved snapshot path is invalid.")
    snapshot_value = Path(snapshot_raw)
    if (
        snapshot_value.is_absolute()
        or any(part in {"", ".", ".."} for part in snapshot_value.parts)
        or not snapshot_value.parts
        or snapshot_value.parts[0] != "snapshots"
    ):
        raise ValueError("The saved snapshot path is invalid.")
    snapshot_root = storage_root
    for part in snapshot_value.parts:
        snapshot_root = snapshot_root / part
        if snapshot_root.is_symlink():
            raise RuntimeError("The saved snapshot contains a symbolic link.")
    try:
        snapshot_root.resolve().relative_to(protection_root)
    except ValueError as exc:
        raise ValueError("The saved snapshot path is outside PlanGuard's protection storage.") from exc

    def safe_snapshot_path(value: str | Path) -> Path:
        if not isinstance(value, (str, Path)):
            raise ValueError("The requested backup path is invalid.")
        raw_backup = value.as_posix() if isinstance(value, Path) else value
        if (
            not raw_backup
            or "\\" in raw_backup
            or raw_backup.startswith("/")
            or ntpath.splitdrive(raw_backup)[0]
        ):
            raise ValueError("The requested backup path is invalid.")
        relative_backup = Path(raw_backup)
        if relative_backup.is_absolute() or any(part in {"", ".", ".."} for part in relative_backup.parts):
            raise ValueError("The requested backup path is invalid.")
        candidate = snapshot_root
        for part in relative_backup.parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise RuntimeError("The saved snapshot contains a symbolic link: " + str(relative_backup))
        try:
            candidate.resolve().relative_to(snapshot_root.resolve())
        except ValueError as exc:
            raise ValueError("The requested backup path is outside the saved snapshot.") from exc
        return candidate

    def verify_backup(entry_item: dict[str, Any], source_item: Path) -> None:
        if not source_item.is_file() or source_item.is_symlink():
            raise FileNotFoundError("The saved backup is missing: " + str(entry_item.get("path", "")))
        expected_hash = entry_item.get("sha256")
        if not isinstance(expected_hash, str) or _sha256(source_item) != expected_hash:
            raise RuntimeError("Snapshot integrity check failed for: " + str(entry_item.get("path", "")))

    def ensure_directory_without_symlinks(directory: Path) -> None:
        relative_directory = directory.relative_to(project)
        current = project
        for part in relative_directory.parts:
            current = current / part
            if current.is_symlink():
                current.unlink()
            elif current.exists() and not current.is_dir():
                current.unlink()
            current.mkdir(exist_ok=True)

    def remove_destination_file(destination: Path) -> None:
        if destination.is_symlink():
            destination.unlink()
        elif destination.is_dir():
            shutil.rmtree(destination)
        elif destination.exists():
            destination.unlink()

    if entry.get("kind") == "directory":
        prefix = relative.rstrip("/") + "/"
        directory_entries = [
            item for item in validated_entries
            if item.get("kind") == "directory"
            and (item.get("path") == relative or item["path"].startswith(prefix))
        ]
        file_entries = [
            item for item in validated_entries
            if item.get("kind") == "file" and item["path"].startswith(prefix)
        ]

        # Verify the entire requested folder snapshot before changing the project.
        root_backup = safe_snapshot_path(Path("files") / Path(relative))
        if not root_backup.is_dir():
            raise FileNotFoundError("The folder snapshot is missing: " + relative)
        for directory_entry in directory_entries:
            backup_directory = safe_snapshot_path(Path("files") / Path(directory_entry["path"]))
            if not backup_directory.is_dir():
                raise FileNotFoundError("The folder snapshot is missing: " + str(directory_entry["path"]))

        verified_files: list[tuple[dict[str, Any], Path]] = []
        for file_entry in file_entries:
            expected_backup = (Path("files") / Path(file_entry["path"])).as_posix()
            if file_entry.get("backup") != expected_backup:
                raise ValueError("The protection manifest backup path does not match its project path.")
            source = safe_snapshot_path(file_entry.get("backup", ""))
            verify_backup(file_entry, source)
            verified_files.append((file_entry, source))

        for directory_entry in sorted(directory_entries, key=lambda item: len(Path(item["path"]).parts)):
            ensure_directory_without_symlinks(project / Path(directory_entry["path"]))

        for file_entry, source in verified_files:
            destination = project / Path(file_entry["path"])
            ensure_directory_without_symlinks(destination.parent)
            remove_destination_file(destination)
            shutil.copy2(source, destination)
    else:
        expected_backup = (Path("files") / Path(relative)).as_posix()
        if entry.get("backup") != expected_backup:
            raise ValueError("The protection manifest backup path does not match its project path.")
        source = safe_snapshot_path(entry.get("backup", ""))
        verify_backup(entry, source)
        ensure_directory_without_symlinks(target.parent)
        remove_destination_file(target)
        shutil.copy2(source, target)

    return relative

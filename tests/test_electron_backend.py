from planguard import electron_backend


def test_load_project_returns_tasks_and_progress(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [ ] Add app [files: app.py]\n- [x] Add docs [files: README.md]\n",
        encoding="utf-8",
    )

    result = electron_backend.dispatch(
        "load_project",
        {"project_dir": str(tmp_path), "plan_file": str(plan)},
    )

    assert result["summary"]["total"] == 2
    assert result["summary"]["done"] == 1
    assert result["tasks"][0]["id"] == "1.1"
    assert result["tasks"][0]["files"] == ["app.py"]


def test_validate_project_in_no_git_mode(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [ ] Add app [files: app.py]\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("print('hello')", encoding="utf-8")

    result = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "mode": "nogit",
        },
    )

    assert result["changed_files"] == ["app.py"]
    assert result["ok"] is True
    assert result["counts"] == {"errors": 0, "warnings": 0}


def test_validate_project_reports_unplanned_files(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [ ] Add app [files: app.py]\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("print('hello')", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("note", encoding="utf-8")

    result = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "mode": "nogit",
        },
    )

    assert result["counts"]["warnings"] == 1
    assert result["issues"][0]["file"] == "notes.txt"
    assert result["issues"][0]["code"] == "unplanned_file"
    assert result["issues"][0]["task_title"] == ""


def test_create_plan_does_not_overwrite_existing_file(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text("keep this", encoding="utf-8")

    response = electron_backend.handle_request({
        "id": 7,
        "method": "create_plan",
        "payload": {"project_dir": str(tmp_path), "plan_file": "PLAN.txt"},
    })

    assert response["id"] == 7
    assert response["ok"] is False
    assert plan.read_text(encoding="utf-8") == "keep this"


def test_handle_request_rejects_unknown_methods():
    response = electron_backend.handle_request({
        "id": "request-1",
        "method": "run_arbitrary_command",
        "payload": {},
    })

    assert response["id"] == "request-1"
    assert response["ok"] is False
    assert "Unsupported backend operation" in response["error"]


def test_handle_request_preserves_request_id():
    response = electron_backend.handle_request({
        "id": 4,
        "method": "get_version",
        "payload": {},
    })

    assert response["id"] == 4
    assert response["ok"] is True
    assert response["data"]["version"] == electron_backend.__version__


def test_load_project_includes_plan_text_and_source_line_numbers(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "# Project\n\n## Stage\n- [ ] Create app [files: app.py]\n",
        encoding="utf-8",
    )

    result = electron_backend.dispatch(
        "load_project",
        {"project_dir": str(tmp_path), "plan_file": str(plan)},
    )

    assert result["plan_text"].startswith("# Project")
    assert result["tasks"][0]["line"] == 4


def test_save_plan_updates_tasks_and_progress(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] First task [files: first.py]\n", encoding="utf-8")
    (tmp_path / "first.py").write_text("print('first')", encoding="utf-8")

    result = electron_backend.dispatch(
        "save_plan",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "text": (
                "## Stage\n"
                "- [x] First task [files: first.py]\n"
                "- [ ] Second task [files: second.py]\n"
            ),
        },
    )

    assert result["summary"] == {"total": 2, "done": 1, "open": 1, "progress": "1/2"}
    assert "[x] First task" in plan.read_text(encoding="utf-8")


def test_task_completion_requires_expected_paths_and_creates_recovery_snapshot(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Create app [files: src/app.py]\n", encoding="utf-8")
    source = tmp_path / "src" / "app.py"
    source.parent.mkdir()
    source.write_text("original", encoding="utf-8")

    result = electron_backend.dispatch(
        "set_task_status",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "task_id": "1.1",
            "done": True,
        },
    )
    assert result["summary"]["done"] == 1
    assert "[x] Create app" in plan.read_text(encoding="utf-8")

    source.write_text("changed", encoding="utf-8")
    validation = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "mode": "nogit",
        },
    )
    issue = next(item for item in validation["issues"] if item["code"] == "protected_file_modified")
    assert issue["file"] == "src/app.py"
    assert issue["restore_available"] is True

    restored = electron_backend.dispatch(
        "restore_protected_path",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "task_id": "1.1",
            "path": "src/app.py",
        },
    )
    assert restored["restored"] == "src/app.py"
    assert source.read_text(encoding="utf-8") == "original"


def test_deleted_protected_folder_can_be_restored(tmp_path):
    import shutil

    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Add assets [files: assets/]\n", encoding="utf-8")
    image = tmp_path / "assets" / "logo.svg"
    image.parent.mkdir()
    image.write_text("<svg/>", encoding="utf-8")

    electron_backend.dispatch(
        "set_task_status",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "task_id": "1.1",
            "done": True,
        },
    )
    shutil.rmtree(tmp_path / "assets")

    validation = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "mode": "nogit",
        },
    )
    assert any(item["code"] == "protected_folder_deleted" for item in validation["issues"])

    electron_backend.dispatch(
        "restore_protected_path",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "task_id": "1.1",
            "path": "assets/",
        },
    )
    assert image.read_text(encoding="utf-8") == "<svg/>"


def test_no_git_scan_includes_empty_directories(tmp_path):
    from planguard.cli import get_local_entries

    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Prepare folder [files: empty-folder/]\n", encoding="utf-8")
    (tmp_path / "empty-folder").mkdir()

    entries = get_local_entries(tmp_path, plan)
    assert {"path": "empty-folder", "kind": "directory", "status": "present"} in entries


def test_new_files_and_folders_inside_protected_folder_are_reported(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Add assets [files: assets/]\n", encoding="utf-8")
    original = tmp_path / "assets" / "logo.svg"
    original.parent.mkdir()
    original.write_text("<svg/>", encoding="utf-8")

    electron_backend.dispatch(
        "set_task_status",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "task_id": "1.1",
            "done": True,
        },
    )

    new_folder = tmp_path / "assets" / "new"
    new_folder.mkdir()
    (new_folder / "unexpected.txt").write_text("extra", encoding="utf-8")
    (tmp_path / "assets" / "extra.txt").write_text("extra", encoding="utf-8")

    result = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(tmp_path),
            "plan_file": str(plan),
            "mode": "nogit",
        },
    )
    codes = {item["code"] for item in result["issues"]}
    assert "protected_folder_added" in codes
    assert "protected_file_added" in codes


def test_load_project_reports_required_path_readiness(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [ ] Build app [files: src/app.py, assets/]\n",
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("print('ok')", encoding="utf-8")

    result = electron_backend.dispatch(
        "load_project",
        {"project_dir": str(tmp_path), "plan_file": str(plan)},
    )

    task = result["tasks"][0]
    assert task["paths_present"] is False
    assert task["missing_paths"] == ["assets/"]
    assert task["paths_required"] == 2



def test_desktop_protection_snapshots_live_outside_the_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Create app [files: src/app.py]\n", encoding="utf-8")
    source = project / "src" / "app.py"
    source.parent.mkdir()
    source.write_text("original", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project-key"

    electron_backend.dispatch(
        "set_task_status",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "task_id": "1.1",
            "done": True,
            "protection_dir": str(protection_dir),
        },
    )

    assert (protection_dir / "protected.json").is_file()
    assert not (project / ".planguard").exists()

    source.write_text("changed", encoding="utf-8")
    result = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "mode": "nogit",
            "protection_dir": str(protection_dir),
        },
    )
    issue = next(item for item in result["issues"] if item["code"] == "protected_file_modified")
    assert issue["file"] == "src/app.py"

    electron_backend.dispatch(
        "restore_protected_path",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "task_id": "1.1",
            "path": "src/app.py",
            "protection_dir": str(protection_dir),
        },
    )
    assert source.read_text(encoding="utf-8") == "original"


def test_backend_rejects_protection_storage_inside_project(tmp_path):
    import pytest

    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Create app [files: app.py]\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("print('ready')", encoding="utf-8")

    with pytest.raises(ValueError, match="outside the selected project"):
        electron_backend.dispatch(
            "set_task_status",
            {
                "project_dir": str(tmp_path),
                "plan_file": str(plan),
                "task_id": "1.1",
                "done": True,
                "protection_dir": str(tmp_path / "snapshots"),
            },
        )


def test_no_git_scan_reports_build_and_dist_directories(tmp_path):
    from planguard.cli import get_local_entries

    plan = tmp_path / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Build assets [files: build/, dist/]\n", encoding="utf-8")
    (tmp_path / "build").mkdir()
    (tmp_path / "dist").mkdir()
    (tmp_path / "build" / "large-output.bin").write_bytes(b"output")

    entries = get_local_entries(tmp_path, plan)
    directories = {item["path"] for item in entries if item["kind"] == "directory"}
    assert {"build", "dist"} <= directories
    assert "build/large-output.bin" not in {item["path"] for item in entries}



def test_validate_requires_explicit_completion_before_creating_snapshot(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text("## Stage\n- [x] Create app [files: app.py]\n", encoding="utf-8")
    source = project / "app.py"
    source.write_text("original", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project-key"
    payload = {
        "project_dir": str(project),
        "plan_file": str(plan),
        "mode": "nogit",
        "protection_dir": str(protection_dir),
    }

    first = electron_backend.dispatch("validate_project", payload)
    assert any(item["code"] == "protection_baseline_missing" for item in first["issues"])
    assert not (protection_dir / "protected.json").exists()

    # Only the explicit task-status transition is allowed to establish a baseline.
    electron_backend.dispatch(
        "set_task_status",
        {**payload, "task_id": "1.1", "done": False},
    )
    electron_backend.dispatch(
        "set_task_status",
        {**payload, "task_id": "1.1", "done": True},
    )
    assert (protection_dir / "protected.json").is_file()

    source.write_text("changed", encoding="utf-8")
    second = electron_backend.dispatch("validate_project", payload)
    assert any(item["code"] == "protected_file_modified" for item in second["issues"])


def test_validate_reports_done_task_with_missing_paths_and_no_snapshot(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text("## Stage\n- [x] Create app [files: missing.py]\n", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project-key"

    result = electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "mode": "nogit",
            "protection_dir": str(protection_dir),
        },
    )

    issue = next(item for item in result["issues"] if item["code"] == "completed_task_snapshot_missing")
    assert issue["missing_paths"] == ["missing.py"]
    assert issue["task_id"] == "1.1"
    assert not (protection_dir / "protected.json").exists()


def test_validate_project_uses_external_key_to_authenticate_manifest(tmp_path):
    import json

    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [x] Protect app [files: app.py]\n",
        encoding="utf-8",
    )
    (project / "app.py").write_text("print('safe')", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    payload = {
        "project_dir": str(project),
        "plan_file": str(plan),
        "mode": "nogit",
        "protection_dir": str(protection_dir),
        "protection_key_file": str(key_file),
    }

    first = electron_backend.dispatch("validate_project", payload)
    assert any(issue["code"] == "protection_baseline_missing" for issue in first["issues"])
    assert not key_file.exists()
    assert not (protection_dir / "protected.json").exists()

    # The first trusted snapshot is created only after an explicit reopen -> complete action.
    electron_backend.dispatch(
        "set_task_status", {**payload, "task_id": "1.1", "done": False}
    )
    electron_backend.dispatch(
        "set_task_status", {**payload, "task_id": "1.1", "done": True}
    )
    assert key_file.is_file()
    assert (protection_dir / "protected.json").is_file()
    trusted = electron_backend.dispatch("validate_project", payload)
    assert not any(issue["code"] == "protection_manifest_untrusted" for issue in trusted["issues"])

    manifest_path = protection_dir / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"]["1.1"]["title"] = "Changed without key"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    import pytest
    with pytest.raises(RuntimeError, match="manifest integrity check failed"):
        electron_backend.dispatch("validate_project", payload)


def test_passive_validation_does_not_create_integrity_key_parent(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Add app [files: app.py]\n", encoding="utf-8")
    (project / "app.py").write_text("print('ok')", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project-key"
    key_file = tmp_path / "user-data" / "protection-keys" / "nested" / "project.key"

    electron_backend.dispatch(
        "validate_project",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "mode": "nogit",
            "protection_dir": str(protection_dir),
            "protection_key_file": str(key_file),
        },
    )

    assert not key_file.parent.exists()



def test_complete_ready_tasks_marks_all_present_tasks_and_creates_snapshots(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text(
        "## Stage\n"
        "- [ ] First task [files: first.py]\n"
        "- [ ] Second task [files: assets/]\n"
        "- [ ] Missing task [files: missing.py]\n",
        encoding="utf-8",
    )
    (project / "first.py").write_text("first", encoding="utf-8")
    (project / "assets").mkdir()
    (project / "assets" / "logo.txt").write_text("logo", encoding="utf-8")
    protection_dir = tmp_path / "user-data" / "protection" / "project-key"

    result = electron_backend.dispatch(
        "complete_ready_tasks",
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "protection_dir": str(protection_dir),
        },
    )

    assert result["completed_count"] == 2
    assert result["summary"]["done"] == 2
    assert [task["done"] for task in result["tasks"]] == [True, True, False]
    assert (protection_dir / "protected.json").is_file()
    assert set(__import__("json").loads((protection_dir / "protected.json").read_text())["tasks"]) == {"1.1", "1.2"}
    assert "- [ ] Missing task" in plan.read_text(encoding="utf-8")


def test_complete_ready_tasks_does_not_complete_tasks_without_required_paths(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text(
        "## Stage\n"
        "- [ ] No paths\n"
        "- [ ] Missing path [files: missing.py]\n",
        encoding="utf-8",
    )

    result = electron_backend.dispatch(
        "complete_ready_tasks",
        {"project_dir": str(tmp_path), "plan_file": str(plan)},
    )

    assert result["completed_count"] == 0
    assert result["summary"]["done"] == 0
    assert "[ ] No paths" in plan.read_text(encoding="utf-8")
    assert "[ ] Missing path" in plan.read_text(encoding="utf-8")


def test_dispatch_serializes_project_requests_with_project_lock(tmp_path, monkeypatch):
    import threading
    import time
    from planguard import electron_backend

    project = tmp_path / "project"
    project.mkdir()
    first_entered = threading.Event()
    release_first = threading.Event()
    second_entered = threading.Event()
    results = []

    def fake_dispatch(method, payload):
        request = payload["request"]
        if request == "first":
            first_entered.set()
            assert release_first.wait(3)
        else:
            second_entered.set()
        return request

    monkeypatch.setattr(electron_backend, "_dispatch_unlocked", fake_dispatch)

    def invoke(request):
        results.append(electron_backend.dispatch(
            "test_lock", {"project_dir": str(project), "request": request}
        ))

    first = threading.Thread(target=invoke, args=("first",))
    second = threading.Thread(target=invoke, args=("second",))
    first.start()
    assert first_entered.wait(2)
    second.start()
    time.sleep(0.1)
    assert not second_entered.is_set(), "second request bypassed the project lock"
    release_first.set()
    first.join(3)
    second.join(3)
    assert not first.is_alive() and not second.is_alive()
    assert second_entered.is_set()
    assert sorted(results) == ["first", "second"]
    lock_files = list((project / ".planguard" / "locks").glob("*.lock"))
    assert len(lock_files) == 1


def test_transactional_save_commits_plan_and_protection_once(tmp_path):
    from pathlib import Path
    from planguard.protection import (
        _get_integrity_key, _load_state, _read_generation_checkpoint,
    )

    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text(
        "## Stage\n- [ ] Create app [files: src/app.py]\n",
        encoding="utf-8",
        newline="",
    )
    source = project / "src" / "app.py"
    source.parent.mkdir()
    source.write_text("original", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project-key"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    payload = {
        "project_dir": str(project),
        "plan_file": str(plan),
        "mode": "nogit",
        "protection_dir": str(storage),
        "protection_key_file": str(key_file),
        "task_id": "1.1",
        "done": True,
    }

    result = electron_backend.dispatch("set_task_status", payload)

    assert result["summary"]["done"] == 1
    assert "[x] Create app" in plan.read_text(encoding="utf-8")
    assert key_file.is_file()
    assert Path(str(key_file) + ".install").is_file()
    assert (storage / "protected.json").is_file()
    assert not (storage / ".planguard-transaction.json").exists()

    state = _load_state(project, storage, key_file)
    key = _get_integrity_key(project, storage, key_file, create=False)
    checkpoint = _read_generation_checkpoint(key_file, key)
    assert checkpoint is not None
    assert state["generation"] == checkpoint["generation"] == 2
    assert state["last_commit"]["kind"] == "commit"
    assert state["last_commit"]["generation"] == 2
    assert state["last_commit"]["generation_before"] == 1
    assert state["last_commit"]["plan_sha256_after"] == __import__("hashlib").sha256(
        plan.read_bytes()
    ).hexdigest()
    task = state["tasks"]["1.1"]
    snapshot_root = storage / task["snapshot"]
    assert snapshot_root.is_dir()
    assert (snapshot_root / "files" / "src" / "app.py").read_text(encoding="utf-8") == "original"


def test_validate_is_read_only_for_authenticated_protection_generation(tmp_path):
    from planguard.protection import _load_state, _read_generation_checkpoint, _get_integrity_key

    project = tmp_path / "project"
    project.mkdir()
    plan = project / "PLAN.txt"
    plan.write_text("## Stage\n- [ ] Create app [files: app.py]\n", encoding="utf-8")
    (project / "app.py").write_text("original", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project-key"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    payload = {
        "project_dir": str(project),
        "plan_file": str(plan),
        "mode": "nogit",
        "protection_dir": str(storage),
        "protection_key_file": str(key_file),
    }

    electron_backend.dispatch("set_task_status", {**payload, "task_id": "1.1", "done": True})
    key = _get_integrity_key(project, storage, key_file, create=False)
    before = _read_generation_checkpoint(key_file, key)["generation"]
    electron_backend.dispatch("validate_project", payload)
    after = _read_generation_checkpoint(key_file, key)["generation"]
    assert after == before

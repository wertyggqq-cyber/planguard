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

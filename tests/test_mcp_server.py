import io
import json
import subprocess
import sys
from pathlib import Path

from planguard import cli, mcp_server


def call_tool(name, arguments):
    response = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    })
    assert "result" in response, response
    return response["result"]


def payload(result):
    assert result["content"][0]["type"] == "text"
    return json.loads(result["content"][0]["text"])


def write_plan(tmp_path, content):
    plan_path = tmp_path / "PLAN.txt"
    plan_path.write_text(content, encoding="utf-8")
    return plan_path


def test_initialize_negotiates_protocol_and_lists_tools():
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "0.1"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    raw_out = io.BytesIO()
    assert mcp_server.serve(
        io.BytesIO("\n".join(json.dumps(m) for m in messages).encode("utf-8") + b"\n"),
        raw_out,
    ) == 0

    replies = [json.loads(line) for line in raw_out.getvalue().splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2]

    init_result = replies[0]["result"]
    assert init_result["protocolVersion"] == "2025-06-18"
    assert init_result["serverInfo"]["name"] == "planguard"
    assert "tools" in init_result["capabilities"]
    assert "validate_changes" in init_result["instructions"]

    names = {tool["name"] for tool in replies[1]["result"]["tools"]}
    assert names == {
        "validate_changes",
        "list_tasks",
        "can_complete_task",
        "complete_task",
    }


def test_initialize_falls_back_to_supported_protocol_version():
    response = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "1999-01-01"},
    })
    assert response["result"]["protocolVersion"] == mcp_server.SUPPORTED_PROTOCOL_VERSIONS[0]


def test_ping_and_unknown_method():
    assert mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "ping"})["result"] == {}
    response = mcp_server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "nope"})
    assert response["error"]["code"] == -32601


def test_notifications_get_no_response():
    assert mcp_server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_parse_error_does_not_stop_the_server():
    raw_out = io.BytesIO()
    raw_in = io.BytesIO(b"not json\n{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"ping\"}\n")
    assert mcp_server.serve(raw_in, raw_out) == 0
    replies = [json.loads(line) for line in raw_out.getvalue().splitlines()]
    assert replies[0]["error"]["code"] == -32700
    assert replies[1]["result"] == {}


def test_unknown_tool_and_bad_arguments_are_invalid_params():
    response = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    assert response["error"]["code"] == -32602

    response = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "complete_task", "arguments": {}},
    })
    assert response["error"]["code"] == -32602
    assert "task_id" in response["error"]["message"]

    response = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "list_tasks", "arguments": {"project_root": 42}},
    })
    assert response["error"]["code"] == -32602


def test_validate_changes_flags_unplanned_and_completed_task_files(tmp_path):
    write_plan(
        tmp_path,
        "## Stage 1\n"
        "- [ ] Build app [files: app.py]\n"
        "- [x] Finished task [files: done.py]\n",
    )
    result = call_tool("validate_changes", {
        "files": ["app.py", "other.py", "done.py"],
        "project_root": str(tmp_path),
    })
    assert result["isError"] is False
    data = payload(result)
    assert data["source"] == "files"
    assert data["changed_files"] == ["app.py", "other.py", "done.py"]
    codes = {(issue["code"], issue["file"]) for issue in data["issues"]}
    assert ("unplanned_file", "other.py") in codes
    assert ("completed_task_regression", "done.py") in codes
    assert data["counts"] == {"errors": 0, "warnings": 2}
    assert data["strict"] is False
    assert data["ok"] is True

    strict = payload(call_tool("validate_changes", {
        "files": ["other.py"],
        "strict": True,
        "project_root": str(tmp_path),
    }))
    assert strict["ok"] is False


def test_validate_changes_directory_mode(tmp_path):
    plan = write_plan(tmp_path, "## Stage\n- [ ] Build app [files: app.py]\n")
    (tmp_path / "app.py").write_text("print('ok')\n", encoding="utf-8")
    (tmp_path / "extra.txt").write_text("unplanned\n", encoding="utf-8")

    data = payload(call_tool("validate_changes", {
        "project_root": str(tmp_path),
        "mode": "directory",
    }))
    assert data["source"] == "directory"
    assert "extra.txt" in data["changed_files"]
    assert plan.name not in data["changed_files"]
    assert [(issue["code"], issue["file"]) for issue in data["issues"]] == [
        ("unplanned_file", "extra.txt")
    ]


def test_validate_changes_git_mode_uses_change_entries(tmp_path, monkeypatch):
    write_plan(tmp_path, "## Stage\n- [ ] Build app [files: app.py]\n")
    monkeypatch.setattr(mcp_server, "find_git_root", lambda start=None: tmp_path)
    monkeypatch.setattr(mcp_server, "get_git_change_entries", lambda root: [
        {"path": "app.py", "kind": "file", "status": "modified"},
        {"path": "gone.py", "kind": "file", "status": "deleted"},
    ])

    data = payload(call_tool("validate_changes", {"project_root": str(tmp_path)}))
    assert data["source"] == "git"
    assert data["changed_files"] == ["app.py", "gone.py"]
    assert [(issue["code"], issue["file"]) for issue in data["issues"]] == [
        ("unplanned_path_deleted", "gone.py")
    ]


def test_validate_changes_without_git_repository_returns_tool_error(tmp_path, monkeypatch):
    write_plan(tmp_path, "## Stage\n- [ ] Build app [files: app.py]\n")
    monkeypatch.setattr(mcp_server, "find_git_root", lambda start=None: None)

    result = call_tool("validate_changes", {"project_root": str(tmp_path)})
    assert result["isError"] is True
    assert "Git-репозиторий не найден" in payload(result)["error"]


def test_list_tasks_returns_summary_and_filters(tmp_path):
    write_plan(
        tmp_path,
        "## Stage 1\n"
        "- [ ] Build app [files: app.py]\n"
        "- [x] Finished task [files: done.py]\n",
    )
    data = payload(call_tool("list_tasks", {"project_root": str(tmp_path)}))
    assert data["summary"] == {"total": 2, "done": 1, "open": 1, "progress": "1/2"}
    assert [task["id"] for task in data["tasks"]] == ["1.1", "1.2"]

    open_tasks = payload(call_tool("list_tasks", {
        "project_root": str(tmp_path), "status": "open",
    }))
    assert [task["id"] for task in open_tasks["tasks"]] == ["1.1"]
    assert open_tasks["count"] == 1

    done_tasks = payload(call_tool("list_tasks", {
        "project_root": str(tmp_path), "status": "done",
    }))
    assert [task["title"] for task in done_tasks["tasks"]] == ["Finished task"]


def test_can_complete_task_with_explicit_files(tmp_path):
    write_plan(
        tmp_path,
        "## Stage\n- [ ] Build app [files: app.py, tests/test_app.py]\n",
    )
    ready = payload(call_tool("can_complete_task", {
        "task_id": "1.1",
        "files": ["app.py", "tests/test_app.py"],
        "project_root": str(tmp_path),
    }))
    assert ready["ok"] is True
    assert ready["can_complete"] is True

    not_ready = payload(call_tool("can_complete_task", {
        "task_id": "1.1",
        "files": ["app.py"],
        "project_root": str(tmp_path),
    }))
    assert not_ready["ok"] is False
    assert not_ready["can_complete"] is False
    assert "tests/test_app.py" in not_ready["reason"]


def test_complete_task_ticks_checkbox_only_when_ready(tmp_path):
    plan = write_plan(
        tmp_path,
        "## Stage\n"
        "- [ ] Build app [files: app.py]\n"
        "- [ ] Write docs [files: docs.md]\n",
    )

    refused = payload(call_tool("complete_task", {
        "task_id": "1.1",
        "files": ["other.py"],
        "project_root": str(tmp_path),
    }))
    assert refused["ok"] is False
    assert refused["changed"] is False
    assert refused["can_complete"] is False
    assert "- [ ] Build app" in plan.read_text(encoding="utf-8")

    completed = payload(call_tool("complete_task", {
        "task_id": "1.1",
        "files": ["app.py"],
        "project_root": str(tmp_path),
    }))
    assert completed["ok"] is True
    assert completed["changed"] is True
    assert completed["done"] is True
    assert completed["summary"] == {"total": 2, "done": 1, "open": 1, "progress": "1/2"}
    text = plan.read_text(encoding="utf-8")
    assert "- [x] Build app [files: app.py]" in text
    assert "- [ ] Write docs [files: docs.md]" in text


def test_complete_task_is_idempotent_for_done_task(tmp_path):
    plan = write_plan(tmp_path, "## Stage\n- [x] Done task [files: done.py]\n")
    data = payload(call_tool("complete_task", {
        "task_id": "1.1",
        "files": ["done.py"],
        "project_root": str(tmp_path),
    }))
    assert data["ok"] is True
    assert data["changed"] is False
    assert data["already_done"] is True
    assert "- [x] Done task" in plan.read_text(encoding="utf-8")


def test_complete_task_force_skips_file_check(tmp_path):
    plan = write_plan(tmp_path, "## Stage\n- [ ] Write docs [files: docs.md]\n")
    data = payload(call_tool("complete_task", {
        "task_id": "1.1",
        "force": True,
        "project_root": str(tmp_path),
    }))
    assert data["ok"] is True
    assert data["changed"] is True
    assert "- [x] Write docs [files: docs.md]" in plan.read_text(encoding="utf-8")


def test_complete_task_reports_missing_task(tmp_path):
    write_plan(tmp_path, "## Stage\n- [ ] Build app [files: app.py]\n")
    missing_task = call_tool("complete_task", {
        "task_id": "9.9",
        "files": ["app.py"],
        "project_root": str(tmp_path),
    })
    assert missing_task["isError"] is True
    assert "Задача #9.9 не найдена" in payload(missing_task)["error"]


def test_missing_plan_path_is_reported_as_tool_error(tmp_path):
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    result = call_tool("list_tasks", {"project_root": str(empty_dir)})
    assert result["isError"] is True
    assert "Файл плана не найден" in payload(result)["error"]


def test_complete_task_without_files_and_without_git_is_tool_error(tmp_path, monkeypatch):
    write_plan(tmp_path, "## Stage\n- [ ] Build app [files: app.py]\n")
    monkeypatch.setattr(mcp_server, "find_git_root", lambda start=None: None)
    result = call_tool("complete_task", {
        "task_id": "1.1",
        "project_root": str(tmp_path),
    })
    assert result["isError"] is True
    assert "Не указаны files" in payload(result)["error"]


def test_help_lists_mcp_command(capsys):
    assert cli.main(["-help"]) == 0
    assert "mcp" in capsys.readouterr().out


def test_mcp_command_serves_stdio():
    repo_root = Path(__file__).resolve().parents[1]
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18"},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    completed = subprocess.run(
        [sys.executable, "-m", "planguard", "mcp"],
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        cwd=str(repo_root),
    )
    assert completed.returncode == 0, completed.stderr
    replies = [json.loads(line) for line in completed.stdout.splitlines()]
    assert replies[0]["result"]["serverInfo"]["name"] == "planguard"
    assert len(replies[1]["result"]["tools"]) == 4

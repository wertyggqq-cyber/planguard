import io
import json
import subprocess

from planguard import cli


def test_can_complete_rejects_empty_plan(tmp_path, capsys):
    plan_path = tmp_path / "PLAN.txt"
    plan_path.write_text("# Empty plan\n\nNo tasks yet.", encoding="utf-8")

    class Args:
        plan = str(plan_path)
        task_id = "1.1"
        files = ""

    result = cli.cmd_can_complete(Args())

    captured = capsys.readouterr()
    assert result == 1
    assert "В плане не найдено задач" in captured.err


def test_help_flag_lists_commands(capsys):
    assert cli.main(["-help"]) == 0
    output = capsys.readouterr().out
    for command in ("verify", "status", "check", "init", "task", "version"):
        assert command in output


def test_verify_flag_uses_git_changes(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: ["app.py"])

    assert cli.main(["-verify"]) == 0
    assert "app.py" in capsys.readouterr().out


def test_verify_requires_git_repository(monkeypatch, capsys):
    monkeypatch.setattr(cli, "find_git_root", lambda: None)

    assert cli.main(["verify"]) == 2
    assert "Git-репозиторий не найден" in capsys.readouterr().err


def test_check_uses_git_when_files_are_not_provided(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: ["app.py"])

    assert cli.main(["check"]) == 0
    assert "app.py" in capsys.readouterr().out


def test_init_creates_plan_without_overwriting(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    assert cli.main(["-init"]) == 0
    plan_path = tmp_path / "PLAN.txt"
    original = plan_path.read_text(encoding="utf-8")
    assert "- [ ]" in original

    assert cli.main(["init"]) == 1
    assert plan_path.read_text(encoding="utf-8") == original
    assert "уже существует" in capsys.readouterr().err


def test_init_can_force_overwrite(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    plan_path = tmp_path / "PLAN.txt"
    plan_path.write_text("old content", encoding="utf-8")

    assert cli.main(["init", "--force"]) == 0
    assert "old content" not in plan_path.read_text(encoding="utf-8")


def test_task_command_displays_task_details(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py, tests/test_app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    assert cli.main(["-task", "1.1"]) == 0
    output = capsys.readouterr().out
    assert "Implement feature" in output
    assert "tests/test_app.py" in output


def test_version_command(capsys):
    assert cli.main(["-version"]) == 0
    assert f"PlanGuard {cli.__version__}" in capsys.readouterr().out


def test_get_git_changed_files_includes_untracked_and_deduplicates(tmp_path, monkeypatch):
    calls = []

    def fake_git_output(args, _root):
        calls.append(args)
        if args[:2] == ["diff", "--name-only"]:
            return "tracked.py\0shared.py\0"
        return "new.py\0shared.py\0"

    monkeypatch.setattr(cli, "_git_output", fake_git_output)

    assert cli.get_git_changed_files(tmp_path) == [
        "new.py",
        "shared.py",
        "tracked.py",
    ]
    assert len(calls) == 2


def test_get_git_changed_files_handles_unborn_repository(tmp_path, monkeypatch):
    calls = []

    def fake_git_output(args, _root):
        calls.append(args)
        if args[:2] == ["diff", "--name-only"] and "HEAD" in args:
            raise subprocess.CalledProcessError(128, ["git", *args])
        if args[:2] == ["diff", "--name-only"]:
            return "worktree.py\0"
        if args[:2] == ["diff", "--cached"]:
            return "staged.py\0"
        return ""

    monkeypatch.setattr(cli, "_git_output", fake_git_output)

    assert cli.get_git_changed_files(tmp_path) == ["staged.py", "worktree.py"]
    assert len(calls) == 4



def test_can_complete_uses_git_when_files_are_not_provided(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: src/app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: ["src\\app.py"])

    assert cli.main(["can-complete", "--task-id", "1.1"]) == 0
    assert "Все файлы задачи присутствуют" in capsys.readouterr().out


def test_verify_json_output_is_machine_readable(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: ["app.py"])

    assert cli.main(["verify", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["changed_files"] == ["app.py"]
    assert payload["issues"] == []


def test_verify_json_reports_warning_and_strict_exit_code(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: ["unplanned.py"])

    assert cli.main(["verify", "--json", "--strict"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["counts"]["warnings"] == 1
    assert payload["exit_code"] == 1



def test_help_handles_legacy_windows_console_encoding(monkeypatch):
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding="cp1252", errors="strict")
    monkeypatch.setattr(cli.sys, "stdout", stream)

    assert cli.main(["-help"]) == 0
    stream.flush()
    output = buffer.getvalue().decode("cp1252")
    stream.detach()

    assert "\\u" in output



def test_verify_nogit_scans_folder_without_git(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("print('hello')", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("extra", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "ignored.py").write_text("ignored", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: None)

    assert cli.main(["verify", "-nogit"]) == 0
    output = capsys.readouterr().out
    assert "app.py" in output
    assert "notes.txt" in output
    assert "ignored.py" not in output
    assert cli.get_local_files(tmp_path, tmp_path / "PLAN.txt") == ["app.py", "notes.txt"]


def test_verify_nogit_uses_local_scan_even_inside_git(tmp_path, monkeypatch, capsys):
    (tmp_path / "PLAN.txt").write_text(
        "## Stage\n- [ ] Implement feature [files: app.py]\n",
        encoding="utf-8",
    )
    (tmp_path / "app.py").write_text("print('hello')", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "get_git_changed_files", lambda _root: [])

    assert cli.main(["verify", "-nogit"]) == 0
    assert "app.py" in capsys.readouterr().out



def test_can_complete_matches_absolute_plan_path(tmp_path, monkeypatch, capsys):
    plan_path = tmp_path / "PLAN.txt"
    file_path = tmp_path / "app.py"
    file_path.write_text("print('hello')", encoding="utf-8")
    plan_path.write_text(
        f'## Stage\n- [ ] Implement feature [file:"{file_path.as_posix()}"]\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "find_git_root", lambda: tmp_path)

    class Args:
        plan = "PLAN.txt"
        task_id = "1.1"
        files = "app.py"

    assert cli.cmd_can_complete(Args()) == 0
    assert "Все файлы задачи присутствуют" in capsys.readouterr().out


def test_all_commands_default_to_plan_txt():
    parser = cli.build_parser()
    commands = [
        ["verify"], ["check"], ["status"], ["task", "1.1"],
        ["can-complete", "--task-id", "1.1"], ["init"],
    ]
    for args in commands:
        parsed = parser.parse_args(args)
        assert parsed.plan == "PLAN.txt"



def test_git_scan_excludes_internal_planguard_metadata(tmp_path, monkeypatch):
    outputs = {
        "status": "?? .planguard/protected.json\0?? src/new.py\0",
        "tracked": "src/old.py\0",
    }

    def fake_git_output(args, _root):
        if args[:2] == ["status", "--porcelain=v1"]:
            return outputs["status"]
        if args[:2] == ["ls-files", "-z"]:
            return outputs["tracked"]
        raise AssertionError("Unexpected Git command: " + " ".join(args))

    monkeypatch.setattr(cli, "_git_output", fake_git_output)

    entries = cli.get_git_change_entries(tmp_path)
    assert {item["path"] for item in entries} == {"src/new.py"}


def test_local_scan_excludes_transaction_plan_artifacts(tmp_path):
    plan = tmp_path / "PLAN.txt"
    plan.write_text("# Plan\n", encoding="utf-8")
    (tmp_path / "src.py").write_text("print('ok')", encoding="utf-8")
    (tmp_path / ".planguard-plan-deadbeef.bak").write_text("old plan", encoding="utf-8")
    (tmp_path / ".planguard-plan-deadbeef.tmp").write_text("new plan", encoding="utf-8")
    entries = cli.get_local_entries(tmp_path, plan)
    paths = {item["path"] for item in entries}
    assert paths == {"src.py"}


def test_git_scan_excludes_transaction_artifacts(tmp_path, monkeypatch):
    outputs = {
        "status": (
            "?? .planguard-plan-deadbeef.bak\0"
            "?? src/new.py\0"
            " M docs/.planguard-plan-temp\0"
        ),
        "tracked": "src/old.py\0",
    }

    def fake_git_output(args, _root):
        if args[:2] == ["status", "--porcelain=v1"]:
            return outputs["status"]
        if args[:2] == ["ls-files", "-z"]:
            return outputs["tracked"]
        raise AssertionError("Unexpected Git command: " + " ".join(args))

    monkeypatch.setattr(cli, "_git_output", fake_git_output)
    entries = cli.get_git_change_entries(tmp_path)
    assert {item["path"] for item in entries} == {"src/new.py"}

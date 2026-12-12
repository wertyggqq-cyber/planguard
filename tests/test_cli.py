from argparse import Namespace

from planguard.cli import cmd_can_complete


def test_can_complete_rejects_empty_plan(tmp_path, capsys):
    plan_path = tmp_path / "PLAN.md"
    plan_path.write_text("# Empty plan\n\nNo tasks yet.", encoding="utf-8")

    result = cmd_can_complete(
        Namespace(plan=str(plan_path), task_id="1.1", files="")
    )

    captured = capsys.readouterr()
    assert result == 1
    assert "В плане не найдено задач" in captured.out

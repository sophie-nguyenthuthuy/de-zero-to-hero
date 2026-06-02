"""Test CLI typer end-to-end."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from phoviet_etl.cli import app

runner = CliRunner()


def test_cli_run_report(input_dir: Path, out_dir: Path) -> None:
    result = runner.invoke(
        app,
        ["--input", str(input_dir), "--out", str(out_dir), "--report", "--verbose"],
    )
    assert result.exit_code == 0
    assert (out_dir / "summary.json").exists()
    assert (out_dir / "sales").exists()


def test_cli_dry_run(input_dir: Path, out_dir: Path) -> None:
    result = runner.invoke(app, ["--input", str(input_dir), "--out", str(out_dir), "--dry-run"])
    assert result.exit_code == 0
    assert not (out_dir / "sales").exists()


def test_cli_missing_input_exits_1(tmp_path: Path) -> None:
    result = runner.invoke(app, ["--input", str(tmp_path / "ghost")])
    assert result.exit_code == 1


def test_cli_filter_no_match_exits_2(input_dir: Path, out_dir: Path) -> None:
    result = runner.invoke(
        app,
        ["--input", str(input_dir), "--out", str(out_dir), "--date", "1999-01-01"],
    )
    assert result.exit_code == 2

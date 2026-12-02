"""SWEEP: verdict artifacts land in an explicit directory when injected.

W-16 killed 24/24 workers because adopt() wrote verdict.json/verdict.md to
the process cwd. This is the same shape as W-19's session-config.json: the
script now offers an explicit landing directory (FOREMAN_VERDICT_DIR) with a
cwd fallback for the existing tmp_path-based callers. CI intentionally does
not inject the variable: checkout root is the verdict artifact upload root.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "team"))

from adopt_verdict import adopt
from foreman_run_lib import init_wall, save_wall
from run_adopt_step import run_adopt

VERDICT_DIR_ENV = "FOREMAN_VERDICT_DIR"


def _minimal_work(tmp_path: Path) -> Path:
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    (work / "manifest.json").write_text("{}", encoding="utf-8")
    (work / "plan.json").write_text('{"processes": []}', encoding="utf-8")
    (work / "judgeable.json").write_text("[]", encoding="utf-8")
    return work


def test_verdict_injection_lands_in_sandbox_not_checkout_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real cwd = repo root + injected dir: zero repo-root pollution."""
    monkeypatch.chdir(ROOT)
    sandbox = tmp_path / "verdict-sandbox"
    monkeypatch.setenv(VERDICT_DIR_ENV, str(sandbox))
    wall = init_wall(run_id="sweep-a", issue_number=711)
    wall_path = tmp_path / "foreman-run.json"
    save_wall(wall, wall_path)
    work = _minimal_work(tmp_path)

    adopt(work, wall_path, droid_exit=0, merge_step_ran=False)

    assert (sandbox / "verdict.json").is_file()
    assert (sandbox / "verdict.md").is_file()
    assert not (ROOT / "verdict.json").exists()
    assert not (ROOT / "verdict.md").exists()
    wall_after = json.loads(wall_path.read_text(encoding="utf-8"))
    # Contract names (upload paths / schema member list) are unchanged.
    assert wall_after["validation"]["verdict_path"] == "verdict.json"
    art_key = next(k for k in wall_after["artifacts"] if k.startswith("team-verdict-issue-"))
    assert wall_after["artifacts"][art_key]["required_members"] == ["verdict.json", "verdict.md"]


def test_verdict_without_injection_stays_cwd_relative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Legacy callers (tmp_path chdir) keep the byte-identical landing."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(VERDICT_DIR_ENV, raising=False)
    wall = init_wall(run_id="sweep-b", issue_number=712)
    wall_path = tmp_path / "foreman-run.json"
    save_wall(wall, wall_path)
    work = _minimal_work(tmp_path)

    adopt(work, wall_path, droid_exit=None, merge_step_ran=False)

    assert (tmp_path / "verdict.json").is_file()
    assert (tmp_path / "verdict.md").is_file()


def test_run_adopt_step_reads_injected_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The read side resolves through the same single-source helper."""
    monkeypatch.setenv(VERDICT_DIR_ENV, str(tmp_path))
    monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
    wall = init_wall(run_id="sweep-c", issue_number=713)
    wall_path = tmp_path / "foreman-run.json"
    save_wall(wall, wall_path)
    (tmp_path / "verdict.json").write_text(
        json.dumps({"overall": "pass", "processes": []}), encoding="utf-8"
    )
    import subprocess

    def fake_run(cmd: list[str], **kwargs: object) -> object:
        assert "adopt_verdict.py" in " ".join(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    gh_out = tmp_path / "github-output.txt"
    gh_out.write_text("", encoding="utf-8")

    assert run_adopt(
        wall_path=wall_path,
        work_dir=tmp_path / "work",
        droid_exit=0,
        merge_step_ran=False,
        round_num=1,
        round1_verdict=None,
        github_output=gh_out,
    ) == 0
    assert "overall=pass" in gh_out.read_text(encoding="utf-8")

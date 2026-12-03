"""Worker-seat wrapper enforcement face (wall-v3 skeleton F3 · VAL-WRAP-001/002).

必死样本（常驻 pytest 负例，零网络零真树污染）：
  拒启面（fail-loud exit 2，会话永不启动）——
    门清单缺席 / 畸形 TOML / [seat.worker] 段缺席 / budgets 缺席 /
    droid_wall_sec 键缺失 / token_scope 缺失 / probes 登记缺席 /
    FOREMAN_RUN_PATCH 未置 / prompt 缺席 / 生成配置重解析失败。
  越界写面（out-of-scope-write 判红）——
    fake-droid 桩写白名单外目标 → 扫描点名红；写登记面内 → 零判红正对照。
  接线锁——
    team.yml worker/worker2 会话步经包装器（无裸 timeout…900s droid exec），
    budgets lint 豁免废止后全席裸跑形态零豁免。

负例不碰真树文件：门清单变异走内存 dict＋tmp 探针树（test_seat_caps_contract
的 _mini_toml 序列化基建），越界写走 tmp 工作区。
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CAPS_PATH = REPO_ROOT / "docs/specs/foreman-caps.v1.toml"
TEAM_YML = REPO_ROOT / ".github/workflows/team.yml"
WRAPPER = REPO_ROOT / "scripts/team/run_worker_session.py"
RUNNER = REPO_ROOT / "scripts/team/run_droid_session.py"
PY = Path(sys.executable)

sys.path.insert(0, str(REPO_ROOT / "scripts" / "team"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import run_droid_session  # noqa: E402
import run_worker_session  # noqa: E402
from test_seat_caps_contract import _mini_toml  # noqa: E402

RULE_BARE_DROID_EXEC = "bare-droid-exec"
RULE_OUT_OF_SCOPE_WRITE = "out-of-scope-write"


@pytest.fixture(scope="module")
def caps() -> dict[str, Any]:
    with open(CAPS_PATH, "rb") as fh:
        return tomllib.load(fh)


def _write_probe_caps(tmp_path: Path, mutated: dict[str, Any]) -> Path:
    path = tmp_path / "foreman-caps.v1.toml"
    path.write_text(_mini_toml(mutated), encoding="utf-8")
    return path


def _preflight_args(caps_path: Path, tmp_path: Path):
    prompt = tmp_path / "worker-prompt.txt"
    prompt.write_text("probe", encoding="utf-8")
    return caps_path, "worker", prompt


# ---------------------------------------------------------------------------
# 拒启负例（fail-loud：任何键面缺失都会话永不启动）—— VAL-WRAP-002
# ---------------------------------------------------------------------------


class TestRefuseLaunch:
    def test_missing_caps_file(self, tmp_path: Path) -> None:
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="caps registry missing"):
            run_worker_session.worker_preflight(
                *_preflight_args(tmp_path / "nope.toml", tmp_path)
            )

    def test_corrupt_caps_file(self, tmp_path: Path) -> None:
        bad = tmp_path / "caps.toml"
        bad.write_text("[broken\n", encoding="utf-8")
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="unparseable"):
            run_worker_session.worker_preflight(*_preflight_args(bad, tmp_path))

    def test_missing_seat_section(self, caps: dict[str, Any], tmp_path: Path) -> None:
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match=r"\[seat\.worker\] section missing"):
            run_worker_session.worker_preflight(
                *_preflight_args(_write_probe_caps(tmp_path, mutated), tmp_path)
            )

    def test_missing_budgets(self, caps: dict[str, Any], tmp_path: Path) -> None:
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]["budgets"]
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match=r"\[seat\.worker\.budgets\] missing"):
            run_worker_session.worker_preflight(
                *_preflight_args(_write_probe_caps(tmp_path, mutated), tmp_path)
            )

    def test_missing_droid_wall_sec_key(self, caps: dict[str, Any], tmp_path: Path) -> None:
        """必死样本（feature 定义面）：门清单键缺失（droid_wall_sec）→拒启。"""
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]["budgets"]["droid_wall_sec"]
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="droid_wall_sec"):
            run_worker_session.worker_preflight(
                *_preflight_args(_write_probe_caps(tmp_path, mutated), tmp_path)
            )

    def test_missing_token_scope(self, caps: dict[str, Any], tmp_path: Path) -> None:
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]["authorization"]["token_scope"]
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="token_scope"):
            run_worker_session.worker_preflight(
                *_preflight_args(_write_probe_caps(tmp_path, mutated), tmp_path)
            )

    def test_missing_probes_registration(self, caps: dict[str, Any], tmp_path: Path) -> None:
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]["probes"]
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="probes key missing"):
            run_worker_session.worker_preflight(
                *_preflight_args(_write_probe_caps(tmp_path, mutated), tmp_path)
            )

    def test_missing_prompt_file(self, caps: dict[str, Any], tmp_path: Path) -> None:
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="prompt file missing"):
            run_worker_session.worker_preflight(caps_path=CAPS_PATH, role="worker",
                                                prompt_file=tmp_path / "absent.txt")

    def test_foreman_run_patch_gate(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """FOREMAN_RUN_PATCH=1 是包装器启动前置门；缺席＝拒启（exit 2）。

        chdir 到 tmp＋patch 门在 preflight 之前（B3/B4 修复面）：被拒会话
        零生成物（session-config.json 不落任何盘面），run_session 对 cwd
        无隐式写面。
        """
        monkeypatch.delenv("FOREMAN_RUN_PATCH", raising=False)
        monkeypatch.chdir(tmp_path)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        code = run_droid_session.run_session(
            wall_path=tmp_path / "w.json",
            role="worker",
            prompt_file=prompt,
            stream_out=tmp_path / "s.jsonl",
            exit_out=tmp_path / "e.txt",
            wall_override_sec=None,
            enable_heartbeat=False,
        )
        assert code == 2
        assert not (tmp_path / "s.jsonl").exists()
        assert not (tmp_path / "session-config.json").exists(), (
            "refused session must leave zero artifacts (patch gate precedes preflight)"
        )

    def test_session_config_roundtrip_rejects_drift(self, caps: dict[str, Any]) -> None:
        """生成物必须能被同一校验读回；换入面漂移（键缺失/墙键缺失）必拒。"""
        good = run_worker_session.session_config_json(caps, "worker")
        run_worker_session.parse_session_config(good)
        drifted = json.loads(good)
        del drifted["write_face"]
        with pytest.raises(ValueError, match="missing keys"):
            run_worker_session.parse_session_config(json.dumps(drifted))
        drifted2 = json.loads(good)
        del drifted2["budgets"]["droid_wall_sec"]
        with pytest.raises(ValueError, match="droid_wall_sec"):
            run_worker_session.parse_session_config(json.dumps(drifted2))

    def test_runner_rejects_on_worker_preflight(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """拒启经真实入口（run_session）：门清单键缺失 → exit 2，会话零启动。"""
        mutated = json.loads(json.dumps(caps))
        del mutated["seat"]["worker"]["budgets"]["droid_wall_sec"]
        bad_caps = _write_probe_caps(tmp_path, mutated)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
        monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(bad_caps))
        monkeypatch.chdir(tmp_path)
        code = run_droid_session.run_session(
            wall_path=tmp_path / "w.json",
            role="worker",
            prompt_file=prompt,
            stream_out=tmp_path / "s.jsonl",
            exit_out=tmp_path / "e.txt",
            wall_override_sec=None,
            enable_heartbeat=False,
        )
        assert code == 2, "refuse-to-launch must exit 2"
        assert not (tmp_path / "s.jsonl").exists(), "session must never start"
        assert not (tmp_path / "e.txt").exists(), "exit ledger must not exist"

    # 六形态非法 droid_wall_sec（R4/VAL-WRAP-002：非法值干净拒启面）。
    # bool 在 TOML 里是独立形态（true/false 不是 int），1.5 是 float，"x" 是
    # str——五类值形态＋键缺失共六形态全部必须在 preflight 拒启。
    INVALID_WALL_VALUES = ("x", 0, -1, True, 1.5, False)

    @pytest.mark.parametrize("bad_value", INVALID_WALL_VALUES, ids=lambda v: repr(v))
    def test_runner_rejects_invalid_wall_sec_values(
        self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_value: Any
    ) -> None:
        """非法值经真实入口（run_droid_session.run_session --role worker）：
        exit 2 单行 stderr、零 traceback、零 session-config.json 落盘。"""
        mutated = json.loads(json.dumps(caps))
        mutated["seat"]["worker"]["budgets"]["droid_wall_sec"] = bad_value
        bad_caps = _write_probe_caps(tmp_path, mutated)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
        monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(bad_caps))
        monkeypatch.chdir(tmp_path)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = run_droid_session.run_session(
                wall_path=tmp_path / "w.json",
                role="worker",
                prompt_file=prompt,
                stream_out=tmp_path / "s.jsonl",
                exit_out=tmp_path / "e.txt",
                wall_override_sec=None,
                enable_heartbeat=False,
            )
        assert code == 2, f"invalid value {bad_value!r} must refuse with exit 2"
        lines = [ln for ln in err.getvalue().splitlines() if ln.strip()]
        assert len(lines) == 1, f"refusal must be a single stderr line, got: {lines}"
        assert "Traceback" not in err.getvalue(), "refusal must carry zero traceback"
        assert "worker-session refuse" in lines[0] and "droid_wall_sec" in lines[0]
        assert not (tmp_path / "s.jsonl").exists(), "session must never start"
        assert not (tmp_path / "session-config.json").exists(), (
            "refused session must write zero artifacts (validity check precedes config write)"
        )
        assert not (tmp_path / "e.txt").exists(), "exit ledger must not exist"

    def test_validity_guard_is_first_line_of_defense(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """防线序列锁（守卫变异的机器证据）：有效性校验必须在任何落盘之前。

        非法值 1.5 的探针门清单＋守卫在真实位置 → preflight 拒启且零生成物。
        把校验挪到配置生成/落盘之后的回归（round-1 缺陷形态）会让本断言
        与六形态负例同红；源面锁把「校验在配置生成之前」的文本序钉死。
        """
        mutated = json.loads(json.dumps(caps))
        mutated["seat"]["worker"]["budgets"]["droid_wall_sec"] = 1.5
        bad_caps = _write_probe_caps(tmp_path, mutated)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        # preflight 把 session-config.json 落到解析 cwd（真树污染面）——探针 cwd 隔离。
        monkeypatch.chdir(tmp_path)
        # preflight 直呼：非法值 → WorkerRefuseLaunch，且调用后工作目录零生成物。
        with pytest.raises(run_worker_session.WorkerRefuseLaunch, match="droid_wall_sec"):
            run_worker_session.worker_preflight(bad_caps, "worker", prompt)
        assert not (tmp_path / "session-config.json").exists(), (
            "validity guard must fire before the session config lands on disk"
        )
        # 源面锁：seat_budget_wall_sec 调用在 session_config_json 之前
        # （文本序＝执行序，预防「校验挪后」的静默回归）。
        src = (REPO_ROOT / "scripts/team/run_worker_session.py").read_text(encoding="utf-8")
        preflight = src[src.index("def worker_preflight"):]
        assert preflight.index("seat_budget_wall_sec(caps, role)") < preflight.index("session_config_json(caps, role)"), (
            "validity check must stay ahead of config generation in worker_preflight"
        )


# ---------------------------------------------------------------------------
# 预算读 TOML（不硬编码 900s）—— VAL-WRAP-001
# ---------------------------------------------------------------------------


class TestBudgetFromCaps:
    def test_wall_sec_read_from_caps(self, caps: dict[str, Any]) -> None:
        # 值来自 TOML 登记面，不是包装器常量：改 TOML 值即改执行墙（副本变异）。
        mutated = json.loads(json.dumps(caps))
        assert run_worker_session.seat_budget_wall_sec(mutated, "worker") == 900
        mutated["seat"]["worker"]["budgets"]["droid_wall_sec"] = 777
        assert run_worker_session.seat_budget_wall_sec(mutated, "worker") == 777

    def test_no_budget_literal_in_wrapper(self) -> None:
        text = WRAPPER.read_text(encoding="utf-8")
        assert not re.search(r"\b900\b", text), "wrapper must not carry a 900s budget literal"
        assert "droid_wall_sec" in text

    def test_session_config_carries_caps_budgets(self, caps: dict[str, Any]) -> None:
        config = run_worker_session.build_session_config(caps, "worker")
        assert config["budgets"]["droid_wall_sec"] == 900
        assert config["budgets"]["soft_timeout_sec"] == 1100
        assert config["budgets"]["first_persist_sec"] == 60

    def test_runner_worker_uses_caps_wall(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """真执法链断言（B2 重写）：真实 build_droid_timeout_cmd 的 GNU
        timeout 墙值＝门清单 TOML 值；变异 TOML（900→777）证明执法值随
        TOML 动。不 monkeypatch 被测函数——执法点本体受测。"""
        seen: dict[str, Any] = {}

        def fake_run(cmd, **_):
            seen["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")

        def _launch_with_caps(caps_path: Path, workdir: Path) -> None:
            monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
            monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(caps_path))
            monkeypatch.chdir(workdir)
            monkeypatch.setattr(run_droid_session.subprocess, "run", fake_run)
            seen.clear()
            code = run_droid_session.run_session(
                wall_path=workdir / "w.json",
                role="worker",
                prompt_file=prompt,
                stream_out=workdir / "s.jsonl",
                exit_out=workdir / "e.txt",
                wall_override_sec=None,
                enable_heartbeat=False,
            )
            assert code == 0, "stubbed session must complete"

        # 真树门清单：真 builder 产出的 timeout argv 墙值＝TOML 登记值 900。
        ws900 = tmp_path / "ws900"
        ws900.mkdir()
        _launch_with_caps(CAPS_PATH, ws900)
        with open(CAPS_PATH, "rb") as fh:
            toml_wall = tomllib.load(fh)["seat"]["worker"]["budgets"]["droid_wall_sec"]
        assert toml_wall == 900
        assert seen["cmd"][0] == "timeout" and seen["cmd"][3] == "900s", seen["cmd"]

        # 变异探针树（777）：执法值随 TOML 动——双轨（argv 仍 900）必红。
        # 探针 TOML 与会话工作区分离放置：越界写扫描面只覆盖工作区。
        mutated = json.loads(json.dumps(_load_caps()))
        mutated["seat"]["worker"]["budgets"]["droid_wall_sec"] = 777
        probe_dir = tmp_path / "caps777"
        probe_dir.mkdir()
        probe = probe_dir / "caps777.toml"
        probe.write_text(_mini_toml(mutated), encoding="utf-8")
        ws777 = tmp_path / "ws777"
        ws777.mkdir()
        _launch_with_caps(probe, ws777)
        assert seen["cmd"][3] == "777s", (
            f"enforcement wall must track the TOML value, got {seen['cmd']}"
        )

    def test_build_droid_timeout_cmd_reads_caps_directly(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """执法点直证（不经 run_session）：build_droid_timeout_cmd worker
        分支读门清单正本；FOREMAN_WORKER_CAPS 指向 777 变异树时返回 777，
        指回真树时返回登记值——wall/账面切片不再承载执法值。"""
        for caps_file, expected in (
            (CAPS_PATH, 900),
            (self._probe_caps_777(tmp_path), 777),
        ):
            monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(caps_file))
            cmd, wall_sec = run_droid_session.build_droid_timeout_cmd(
                wall_path=tmp_path / "absent.json",
                role="worker",
                prompt_text="probe",
            )
            assert wall_sec == expected, f"{caps_file}: wall must equal TOML value"
            assert cmd[0] == "timeout" and cmd[3] == f"{expected}s", cmd

    @staticmethod
    def _probe_caps_777(tmp_path: Path) -> Path:
        mutated = json.loads(json.dumps(_load_caps()))
        mutated["seat"]["worker"]["budgets"]["droid_wall_sec"] = 777
        return _write_probe_caps(tmp_path, mutated)


# ---------------------------------------------------------------------------
# 越界写判红（out-of-scope-write）—— VAL-WRAP-002
# ---------------------------------------------------------------------------


class TestOutOfScopeWrites:
    def test_write_outside_face_is_flagged(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """必死样本：fake-droid 桩写白名单外目标 → 包装器记录判红。"""
        monkeypatch.setenv("PROCESS_JSON", json.dumps({"id": "probe", "files": ["probe.py"]}))
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        (tmp_path / "team" / "status").mkdir(parents=True)
        t0 = time.time()
        time.sleep(0.02)
        (tmp_path / "team" / "status" / "probe.json").write_text("{}")      # 登记面内
        (tmp_path / "outside.py").write_text("x")                            # 白名单外
        flagged = run_worker_session.detect_out_of_scope_writes(face, tmp_path, t0=t0)
        assert flagged == ["outside.py"], flagged

    def test_card_allowed_set_honored(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PROCESS_JSON", json.dumps({"id": "probe", "files": ["deliverable.py"]}))
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        t0 = time.time()
        time.sleep(0.02)
        (tmp_path / "deliverable.py").write_text("x")
        (tmp_path / "other.py").write_text("x")
        flagged = run_worker_session.detect_out_of_scope_writes(face, tmp_path, t0=t0)
        assert "deliverable.py" not in flagged
        assert "other.py" in flagged

    def test_pid_placeholder_face_matches(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("PROCESS_JSON", raising=False)
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        (tmp_path / "team" / "handoffs").mkdir(parents=True)
        t0 = time.time()
        time.sleep(0.02)
        (tmp_path / "team" / "handoffs" / "pid42.md").write_text("x")
        flagged = run_worker_session.detect_out_of_scope_writes(face, tmp_path, t0=t0)
        assert flagged == [], flagged

    def test_pre_session_files_not_flagged(self, caps: dict[str, Any], tmp_path: Path) -> None:
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        t0 = time.time()
        (tmp_path / "before.py").write_text("x")  # mtime < t0（本进程时钟内早于 t0 写入有竞态——用显式旧 mtime）
        import os
        os.utime(tmp_path / "before.py", (t0 - 100, t0 - 100))
        flagged = run_worker_session.detect_out_of_scope_writes(face, tmp_path, t0=t0)
        assert flagged == []

    def test_out_of_scope_write_flips_clean_exit_to_one_via_real_entry(
        self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """越界写判红翻转常驻负例（VAL-WRAP-002 R4）：干净退出翻成 exit 1。

        fake-droid 桩（/usr/bin/true）以 worker 身份经真实入口跑完（stubbed
        subprocess.run → exit 0），会话窗口内写白名单外目标 → run_session
        出口必须翻 exit 1 且判词上 stderr；exit 台账（worker-exit 等价面）
        记录翻判后的 1（台账先写后翻＝违约会话记 clean，R1 修正面）。
        变异 `if flagged and exit_code == 0: exit_code = 1` 被剥掉时本负例
        必红（常驻牙齿）。
        """

        def fake_run(cmd, env=None, **_):
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
        monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(CAPS_PATH))
        monkeypatch.delenv("PROCESS_JSON", raising=False)
        monkeypatch.setattr(run_droid_session.subprocess, "run", fake_run)
        monkeypatch.chdir(tmp_path)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        # 会话窗口内越界写：工作区白名单外目标（mtime 晚于 worker_t0）。
        (tmp_path / "outside.py").write_text("x", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = run_droid_session.run_session(
                wall_path=tmp_path / "w.json",
                role="worker",
                prompt_file=prompt,
                stream_out=tmp_path / "s.jsonl",
                exit_out=tmp_path / "e.txt",
                wall_override_sec=None,
                enable_heartbeat=False,
            )
        assert code == 1, (
            "clean session with an out-of-scope write must exit 1 "
            "(verdict flip is load-bearing)"
        )
        assert RULE_OUT_OF_SCOPE_WRITE in err.getvalue(), "verdict must be on stderr"
        assert "outside.py" in err.getvalue(), "verdict must name the offending write"
        # 出口台账面：翻判后的退出码在案（不是先写 0 再翻的失真形态）。
        ledger = (tmp_path / "e.txt").read_text(encoding="utf-8").strip()
        assert ledger == "1", f"exit ledger must record the flipped code, got {ledger!r}"


# ---------------------------------------------------------------------------
# team.yml 接线锁（裸跑废止；lint 豁免同批废止）—— VAL-WRAP-001
# ---------------------------------------------------------------------------


class TestTeamYmlWiring:
    def test_worker_session_steps_invoke_wrapper(self) -> None:
        text = TEAM_YML.read_text(encoding="utf-8")
        for step in ("Worker executes exactly one process card",
                     "Worker executes exactly one process card (round 2)"):
            m = re.search(r"- name: " + re.escape(step) + r"\n(.*?)(?=\n      - name:)", text, flags=re.DOTALL)
            assert m, f"session step missing: {step}"
            chunk = m.group(1)
            assert "run_droid_session.py" in chunk, f"{step} must go through the wrapper entry"
            assert "--role worker" in chunk
            assert not re.search(
                r"timeout\s+--signal=TERM\s+--kill-after=30s\s+\d+s\s+~/\.local/bin/droid\s+exec",
                chunk,
            ), f"{step} still runs bare droid exec"

    def test_no_bare_900s_session_step_in_team_yml(self) -> None:
        """grep '900s' 会话步零命中（feature 验收面）：裸跑字面量废止。"""
        text = TEAM_YML.read_text(encoding="utf-8")
        for m in re.finditer(r"^.*900s.*$", text, flags=re.MULTILINE):
            line = m.group(0)
            assert "droid exec" not in line, f"bare 900s droid exec survived: {line.strip()}"

    def test_budgets_lint_exemption_abolished(self) -> None:
        lint = (REPO_ROOT / "scripts/team/lint_workflow_budgets.py").read_text(encoding="utf-8")
        assert '"900s" in hit.group(0)' not in lint, "worker/900s exemption branch must be gone"

    def test_budgets_lint_red_on_bare_droid_anywhere(self, tmp_path: Path) -> None:
        """lint 豁免废止后：worker 面裸跑形态注入 → 与生产 lint 同判词必红。

        探针文本＝真树 team.yml 的 worker 会话步 chunk 换回裸跑形态；
        判定复用 lint 模块的 BARE_DROID 正则与生产豁免废止后的判定式。
        """
        import lint_workflow_budgets as lint_mod

        text = TEAM_YML.read_text(encoding="utf-8")
        chunk = re.search(
            r"(- name: Worker executes exactly one process card\n)(.*?)(?=\n      - name:)",
            text, flags=re.DOTALL,
        )
        assert chunk, "worker session step chunk not found"
        bare_chunk = chunk.group(2).replace(
            "FOREMAN_RUN_PATCH=1 PYTHONPATH=scripts/team python3 scripts/team/run_droid_session.py",
            "timeout --signal=TERM --kill-after=30s 900s ~/.local/bin/droid exec --auto high",
        )
        assert lint_mod.BARE_DROID.search(bare_chunk), "probe must contain the bare form"
        # 生产判定式（与 lint_workflow_budgets.lint_team_yml 同一逻辑面）：
        errs: list[str] = []
        for hit in lint_mod.BARE_DROID.finditer(bare_chunk):
            if lint_mod.SESSION_RUNNER not in bare_chunk[hit.start(): hit.start() + 400] and (
                "run_worker_session.py" not in bare_chunk[hit.start(): hit.start() + 400]
            ):
                errs.append("bare")
                break
        assert errs, "exemption abolition: bare form must be red even in worker context"
        # 对照：真树现行 chunk（经包装器）必须零裸跑形态。
        assert not lint_mod.BARE_DROID.search(chunk.group(2))

    def test_caps_gate_clean_on_tree(self) -> None:
        """caps-gate 对真树跑 clean（bare-droid-exec 判词生效后真树合规）。"""
        proc = subprocess.run(
            [str(PY), str(REPO_ROOT / "scripts/team/check_seat_caps.py")],
            capture_output=True, text=True, timeout=120,
            cwd=str(REPO_ROOT),  # 测试进程 cwd 可能被先行测试 chdir 污染
        )
        assert proc.returncode == 0, f"caps-gate must be clean on the real tree:\n{proc.stderr}"

    def test_caps_gate_mandate_includes_worker(self, caps: dict[str, Any]) -> None:
        mandate = caps["guard"]["wrapper_mandate"]
        assert "worker" in mandate and "worker2" in mandate
        assert mandate["worker"]["steps"] == ["Worker executes exactly one process card"]
        assert mandate["worker2"]["steps"] == ["Worker executes exactly one process card (round 2)"]


# ---------------------------------------------------------------------------
# 会话级配置生成（工具白名单/写目标/令牌三节）—— VAL-WRAP-001
# ---------------------------------------------------------------------------


class TestSessionConfigGeneration:
    def test_config_sections_from_caps(self, caps: dict[str, Any]) -> None:
        config = run_worker_session.build_session_config(caps, "worker")
        assert set(config) >= {"budgets", "tools_allow", "write_face", "token_policy"}
        # 工具白名单＝api＋local_uses 投影（非空、来自登记面）
        assert config["tools_allow"], "tools_allow must project from caps api/local_uses"
        assert any("worker_prompt_template" in t for t in config["tools_allow"])
        # 写目标预授权＝artifacts workspace-write 面
        paths = {w["path"] for w in config["write_face"]}
        assert any("team/handoffs" in p for p in paths)
        assert any("team/status" in p for p in paths)
        # 令牌 scope 最小化＝会话零 GitHub 令牌
        assert set(config["token_policy"]["session_zeroed"]) == {"GITHUB_TOKEN", "GH_TOKEN"}
        assert "会话步零 GitHub 令牌" in config["token_policy"]["source"]

    def test_token_zeroing_is_machine_injection(self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """令牌置空是包装器注入面：worker 会话子进程 GH 令牌恒空。"""
        seen: dict[str, Any] = {}

        def fake_run(cmd, env=None, **_):
            seen["env"] = env or {}
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
        monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(CAPS_PATH))
        monkeypatch.setenv("GITHUB_TOKEN", "should-be-zeroed")
        monkeypatch.setenv("GH_TOKEN", "should-be-zeroed")
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setattr(run_droid_session.subprocess, "run", fake_run)
        monkeypatch.setattr(
            run_droid_session, "build_droid_timeout_cmd",
            lambda **kw: (["/usr/bin/timeout", "--signal=TERM", "--kill-after=30s", "900s", "/usr/bin/true"], 900),
        )  # noqa: E501
        monkeypatch.chdir(tmp_path)
        run_droid_session.run_session(
            wall_path=tmp_path / "w.json",
            role="worker",
            prompt_file=prompt,
            stream_out=tmp_path / "s.jsonl",
            exit_out=tmp_path / "e.txt",
            wall_override_sec=None,
            enable_heartbeat=False,
        )
        assert seen["env"]["GITHUB_TOKEN"] == ""
        assert seen["env"]["GH_TOKEN"] == ""

    def test_lead_session_shape_untouched(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """lead/validator/replan 会话面保持原形（本批只收 worker/worker2）。"""
        monkeypatch.delenv("FOREMAN_RUN_PATCH", raising=False)
        prompt = tmp_path / "lead-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        code = run_droid_session.run_session(
            wall_path=tmp_path / "w.json",
            role="lead",
            prompt_file=prompt,
            stream_out=tmp_path / "s.jsonl",
            exit_out=tmp_path / "e.txt",
            wall_override_sec=None,
            enable_heartbeat=False,
        )
        assert code == 2
        assert not (tmp_path / "session-config.json").exists()


# ---------------------------------------------------------------------------
# W-19 写位沙盒化（FOREMAN_SESSION_DIR 注入面）——执行面复演
# ---------------------------------------------------------------------------


class TestSessionDirSandbox:
    """写位沙盒面（W-19 根治）：session-config.json 落位随注入目录走。

    死因面（60 轮 A 单 run 46281327537）：包装器把生成物落到进程 cwd——
    CI worker 步 cwd=checkout 根，真树根出现 session-config.json 残渣，
    必死 canary（test_wall_v3_must_die 对 REPO_ROOT 断不存在）误杀合法会话。
    根治＝FOREMAN_SESSION_DIR 注入目录优先（CI team.yml worker/worker2 步
    注 $RUNNER_TEMP 派生沙盒），未注入回退 cwd（存量 tmp_path 形态零改动）。

    本族是执行面复演（step-shell 形态）：真 cwd＝repo 根＋真环境变量注入，
    走 preflight 生产入口——不是 pytest 调用面（chdir tmp）替身。负对照
    证明注入面是载荷的（不注入时 cwd 落点复活＝根治失效即红）。
    """

    def test_injected_dir_receives_config_real_cwd_is_repo_root(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """CI 形态复演：真 cwd=repo 根＋注入沙盒目录 → repo 根零落盘、
        生成物落沙盒、config 带出真实落点。"""
        sandbox = tmp_path / "foreman-session-worker"
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_SESSION_DIR", str(sandbox))
        # 真 cwd=repo 根（60 轮死因形态）——不 chdir tmp，preflight 直接
        # 在真实树 cwd 上执行；任何 cwd 落点回归＝真树污染即红。
        monkeypatch.chdir(REPO_ROOT)
        config = run_worker_session.worker_preflight(CAPS_PATH, "worker", prompt)
        landing = Path(config["session_config_path"])
        assert landing == sandbox.resolve() / "session-config.json", (
            "config path must reflect the injected sandbox landing spot"
        )
        assert landing.is_file(), "session config must persist in the sandbox dir"
        assert json.loads(landing.read_text(encoding="utf-8"))["role"] == "worker"
        # 执行面核心断言：真树根零生成物（canary 语义恒真的直接证据）。
        assert not (REPO_ROOT / "session-config.json").exists(), (
            "sandbox injection must keep the repo root clean (W-19 rerun face)"
        )
        run_worker_session.parse_session_config(
            landing.read_text(encoding="utf-8")
        )  # 沙盒生成物能被同一校验读回

    def test_canary_semantics_hold_under_injection(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """canary 独立复演（VAL-W19-003）：注入形态跑完 preflight 后，
        test_wall_v3_must_die 的真树断言按其原文独立跑绿（语义变真）。
        """
        import test_wall_v3_must_die

        sandbox = tmp_path / "sbx"
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_SESSION_DIR", str(sandbox))
        monkeypatch.chdir(REPO_ROOT)
        run_worker_session.worker_preflight(CAPS_PATH, "worker", prompt)
        # canary 原文断言（:362-364 原样语义，不改族内文本）：
        assert not (test_wall_v3_must_die.REPO_ROOT / "session-config.json").exists(), (
            "family must never write wrapper artifacts into the real tree"
        )

    def test_no_injection_falls_back_to_cwd(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """回退面（兼容面锁定）：未注入 → cwd 落点（存量 tmp_path 形态
        零改动照常绿）；负对照同时证明注入面是载荷的。"""
        monkeypatch.delenv("FOREMAN_SESSION_DIR", raising=False)
        monkeypatch.chdir(tmp_path)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        config = run_worker_session.worker_preflight(CAPS_PATH, "worker", prompt)
        assert Path(config["session_config_path"]) == (tmp_path / "session-config.json").resolve()
        assert (tmp_path / "session-config.json").is_file()
        assert not (REPO_ROOT / "session-config.json").exists()

    def test_injected_dir_is_created_when_missing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """注入目录缺席则创建（RUNNER_TEMP 派生路径首次落位的 CI 形态）。"""
        sandbox = tmp_path / "nested" / "foreman-session"
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_SESSION_DIR", str(sandbox))
        monkeypatch.chdir(REPO_ROOT)
        config = run_worker_session.worker_preflight(CAPS_PATH, "worker", prompt)
        assert Path(config["session_config_path"]).is_file()
        assert not (REPO_ROOT / "session-config.json").exists()

    def test_scanner_exemption_relative_name_arm_tracks_real_landing_spot(
        self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """DL-6 臂一：仅验 run_worker_session 的相对名豁免行。

        回退 cwd 形态下工作区内的 session-config.json 必须零判红；同窗
        越界写正对照仍点名。删掉相对名豁免行（:325）本测试必红。
        """
        workspace = tmp_path / "ws-rel"
        workspace.mkdir()
        monkeypatch.delenv("FOREMAN_SESSION_DIR", raising=False)
        monkeypatch.chdir(workspace)
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        #  isolate arm :325：绝对落点解析到 workspace 外（否则 :307 的
        #  session_config_dir() 绝对豁免会同时命中同一文件，删相对名臂仍绿）。
        sandbox = tmp_path / "sandbox-outside-ws"
        monkeypatch.setenv("FOREMAN_SESSION_DIR", str(sandbox))
        monkeypatch.chdir(workspace)
        t0 = time.time()
        time.sleep(0.02)
        (workspace / "session-config.json").write_text("{}", encoding="utf-8")
        # 正对照用白名单外任意名；不能用 session-config.json 同时充当豁免
        # 对象与正对照（否则删除相对名豁免行后本测试仍绿——DL-6 单臂空转）。
        (workspace / "outside-rel.py").write_text("x", encoding="utf-8")
        flagged = run_worker_session.detect_out_of_scope_writes(
            face, workspace, t0=t0, excluded=[tmp_path / "irrelevant.py"]
        )
        assert flagged == ["outside-rel.py"], flagged

    def test_scanner_exemption_absolute_landing_arm_tracks_real_landing_spot(
        self, caps: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """DL-6 臂二：仅验 :307 绝对落点豁免（与 :325 相对名臂正交）。

        把 :325 相对名臂用的常量临时改名，使它与工作区内的豁免文件不同名；
        :307 的绝对落点仍用原常量经 session_config_dir() 指向同一工作区。
        于是只有 :307 能豁免 landing-only.json，删掉 :307 该文件即被点名。
        """
        workspace = tmp_path / "ws-abs"
        workspace.mkdir()
        monkeypatch.setenv("FOREMAN_SESSION_DIR", str(workspace))
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        original_name = run_worker_session.SESSION_CONFIG_NAME
        config = run_worker_session.worker_preflight(CAPS_PATH, "worker", prompt)
        landing = Path(config["session_config_path"])
        assert landing == workspace / original_name
        # 改名常量使 :325 的相对名判断不匹配 landing 文件名；:307 在检测
        # 时读到的已是改名后的常量，因此把落点文件同步改名为别名落点。
        landing.unlink()  # 原名生成物退出场景（只留别名落点参与扫描）
        monkeypatch.setattr(run_worker_session, "SESSION_CONFIG_NAME", "rel-disabled.json")
        aliased = workspace / "rel-disabled.json"
        aliased.write_text("{}", encoding="utf-8")
        (workspace / "outside-abs.py").write_text("x", encoding="utf-8")
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        t0 = time.time()
        time.sleep(0.02)
        os.utime(aliased, (t0 + 1, t0 + 1))
        os.utime(workspace / "outside-abs.py", (t0 + 1, t0 + 1))
        flagged = run_worker_session.detect_out_of_scope_writes(
            face, workspace, t0=t0, excluded=[]
        )
        assert flagged == ["outside-abs.py"], flagged
        # 结构锁（对 :307 精确判别）：跑完行为断言后查源码 AST——把
        # session_config_dir() 落点加入 excluded_resolved 的语句必须在案。
        # 删掉这一句而保留 :325 时，本断言红（:325 的 delete 由另一例锁）。
        import ast as _ast

        tree = _ast.parse(Path(WRAPPER).read_text(encoding="utf-8"))
        fn = next(
            n
            for n in tree.body
            if isinstance(n, _ast.FunctionDef)
            and n.name == "detect_out_of_scope_writes"
        )
        assert any(
            "session_config_dir()" in _ast.unparse(n)
            and "excluded_resolved.add" in _ast.unparse(n)
            for n in _ast.walk(fn)
        ), "absolute landing spot exclusion arm (:307) must be present"

    def test_team_yml_worker_steps_inject_sandbox_dir(self) -> None:
        """CI 接线锁（VAL-W19-002）：worker/worker2 会话步注入 $RUNNER_TEMP
        派生沙盒目录；线体漂移（注入行被拆）即红。"""
        text = TEAM_YML.read_text(encoding="utf-8")
        for step in ("Worker executes exactly one process card",
                     "Worker executes exactly one process card (round 2)"):
            m = re.search(r"- name: " + re.escape(step) + r"\n(.*?)(?=\n      - name:)", text, flags=re.DOTALL)
            assert m, f"session step missing: {step}"
            chunk = m.group(1)
            assert 'FOREMAN_SESSION_DIR="$RUNNER_TEMP/' in chunk, (
                f"{step} must inject the RUNNER_TEMP-derived sandbox dir"
            )
            invocation = chunk.index("FOREMAN_RUN_PATCH=1")
            assert chunk.index('FOREMAN_SESSION_DIR="$RUNNER_TEMP/') < invocation, (
                f"{step}: sandbox env must be set ahead of the wrapper invocation"
            )


def _load_caps() -> dict[str, Any]:
    with open(CAPS_PATH, "rb") as fh:
        return tomllib.load(fh)

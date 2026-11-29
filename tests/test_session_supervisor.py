"""Out-of-body enforcement supervisor tests (wall-v3 skeleton F4 · VAL-SUP-001/002).

组件面（哨兵先行＋组信号终止序列＋宽限参数＋体外形态）——
  恒挂 fake-droid 桩（真进程组，tmp 内）→ 监督者杀链完整触发：哨兵在案、
  进程组真死、退出码 1（执法已发生＝产物不采信）。
  TERM 屏蔽桩 → 宽限后 SIGKILL 路由（组信号不经会话同意）。
  会话派生同组子进程 → 组信号越界抵达组内全部成员（问题②形态收口）。
  预算内完成 → 零哨兵、退出码透传；宽限参数 LEAD_KILL_GRACE_SEC
  （引擎 run_lead.sh 同名字段）注入与非法值 fail-loud。
E1 失效面必死样本（终审修正版，强制失败优先、无回退路径）——
  监督者被杀（监督进行中 SIGKILL 体外监督者本体）→ 监督记录缺失 →
  产物门拒收（会话产物物理在案仍不采信；体外语义＝会话不陪葬、执法
  通道随监督者死亡而失效，故产物更不可信）。
  哨兵文件不可写 → write_sentinel 抛 SupervisorUnavailable；supervise
  面无哨兵无记录（执法不发生，无回退采认）。
  监督记录缺失/schema 漂移/哨兵在案＋记录并存 → 产物门全拒。
形制对质——
  引擎 run_lead.sh（460922c 钉树，本机在时实读）终止序列五要点：
  哨兵先行于任何信号、LEAD_KILL_GRACE_SEC 同名、负 PID 组信号＋直发
  兜底、宽限满仍存活才 SIGKILL、哨兵在案=产物不采信 bail 序。
零网络零真树污染（tmp 桩进程，autouse fin 扫尾杀组）。
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts" / "team"
CAPS_PATH = REPO_ROOT / "docs/specs/foreman-caps.v1.toml"
# 引擎仓只读参照（mission 钉树 460922c）；路径经 env 覆盖面＋home 推导，
# 零绝对家路径字面量。本机不在时形制对质测试跳过（CI 无引擎仓）。
ENGINE_REPO = Path(os.environ.get("INFRARO_CORE_REPO") or (Path.home() / "infraro-core"))
ENGINE_PIN = "460922c"
ENGINE_PATH = "src/infra_core/engine/droid_review/run_lead.sh"
PY = Path(sys.executable)

sys.path.insert(0, str(SCRIPTS))

import session_supervisor as supervisor  # noqa: E402
import run_worker_session  # noqa: E402

STUB_BACKSTOP_SEC = 120

# fake-droid 恒挂桩：写自身 PID（fin 清理面／E1 存活断言面）后恒挂；
# backstop 是防泄漏底线（即使断言失败也不会留下永生进程）；
# argv[3]=1 时屏蔽 SIGTERM（组信号不经会话同意的证明面）。
STUB_SRC = """\
import os, signal, sys, time
if len(sys.argv) > 3 and sys.argv[3] == "1":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
with open(sys.argv[1], "w") as fh:
    fh.write(str(os.getpid()))
backstop = time.time() + float(sys.argv[2])
while time.time() < backstop:
    time.sleep(0.05)
"""

# 会话派生同组子进程（问题②形态：子进程不换组，组信号越界收割全部成员）。
SPAWNER_SRC = """\
import subprocess, sys, time
subprocess.Popen(
    [sys.executable, sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
print("spawned", flush=True)
time.sleep(float(sys.argv[5]))
"""


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(supervisor.ENV_KILL_GRACE_SEC, raising=False)


@pytest.fixture()
def pidfiles() -> list[Path]:
    return []


@pytest.fixture(autouse=True)
def _fin(pidfiles: list[Path]) -> None:
    """扫尾杀组：测试登记的桩 PID 文件逐一按进程组 SIGKILL（只杀自启进程）。"""
    yield
    for pf in pidfiles:
        try:
            pid = int(pf.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        for kill in (os.killpg, os.kill):
            try:
                kill(pid, signal.SIGKILL)
                break
            except (ProcessLookupError, PermissionError):
                break
            except OSError:
                continue


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _stub(tmp_path: Path, pidfiles: list[Path], *, resist: bool = False) -> tuple[list[str], Path]:
    pidfile = tmp_path / f"stub-{len(pidfiles)}.pid"
    pidfiles.append(pidfile)
    cmd = [str(PY), "-c", STUB_SRC, str(pidfile), str(STUB_BACKSTOP_SEC), "1" if resist else "0"]
    return cmd, pidfile


def _await_pidfile(pidfile: Path, timeout: float = 10.0) -> int:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return int(pidfile.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            time.sleep(0.05)
    raise AssertionError(f"stub never wrote its pid file: {pidfile}")


def _supervise_stub(
    tmp_path: Path,
    pidfiles: list[Path],
    *,
    deadline: float,
    grace: int | None = None,
    resist: bool = False,
) -> tuple[int, Path, Path]:
    cmd, pidfile = _stub(tmp_path, pidfiles, resist=resist)
    run_dir = tmp_path / f"run-{len(pidfiles)}"
    code = supervisor.supervise_session(
        cmd, run_dir=run_dir, deadline_sec=deadline, grace_sec=grace
    )
    return code, run_dir, pidfile


def _assert_group_dead(pidfile: Path) -> None:
    pid = int(pidfile.read_text(encoding="utf-8").strip())
    assert not _pid_alive(pid), f"session pid {pid} still alive — kill chain incomplete"
    try:
        os.killpg(pid, 0)
        raise AssertionError(f"process group {pid} still alive — kill chain incomplete")
    except ProcessLookupError:
        pass


# ---------------------------------------------------------------------------
# 组件面：杀链完整触发（VAL-SUP-001）
# ---------------------------------------------------------------------------


class TestKillChain:
    def test_hang_stub_killed_sentinel_on_file_exit1(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        code, run_dir, pidfile = _supervise_stub(tmp_path, pidfiles, deadline=0.2, grace=0)
        assert code == 1, "enforcement session must exit 1 (products not trusted)"
        assert (run_dir / supervisor.SENTINEL_NAME).exists(), "sentinel must be on file"
        assert supervisor.read_sentinel(run_dir) == supervisor.REASON_SOFT_TIMEOUT
        _assert_group_dead(pidfile)
        record = supervisor.read_outcome(run_dir)
        assert record is not None and record["disposition"] == "terminated"
        assert record["session_exit_code"] in (-15, -9)
        assert record["sentinel_at"] >= record["fired_at"]
        assert record["dead_at"] is not None and record["dead_at"] >= record["sentinel_at"]
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_SENTINEL_ON_FILE in why

    def test_term_resistant_stub_routed_to_sigkill(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        code, run_dir, pidfile = _supervise_stub(
            tmp_path, pidfiles, deadline=0.2, grace=0, resist=True
        )
        assert code == 1
        record = supervisor.read_outcome(run_dir)
        assert record is not None and record["terminated_via"] == "sigkill", (
            "TERM-resistant session must be finished by group SIGKILL"
        )
        _assert_group_dead(pidfile)

    def test_sigterm_group_signal_reaches_same_group_descendants(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        stub_file = tmp_path / "stub.py"
        stub_file.write_text(STUB_SRC, encoding="utf-8")
        child_pidfile = tmp_path / "child.pid"
        pidfiles.append(child_pidfile)
        # 问题②形态：会话 leader（监督者 setsid 启动）派生的子进程不换组
        # ——组信号越过 leader 越界抵达组内全部成员（执法不经会话同意）。
        cmd = [
            str(PY), "-c", SPAWNER_SRC,
            str(stub_file), str(child_pidfile), str(STUB_BACKSTOP_SEC), "0",
            str(STUB_BACKSTOP_SEC),
        ]
        code = supervisor.supervise_session(
            cmd, run_dir=tmp_path / "run-orphan", deadline_sec=0.2, grace_sec=0
        )
        assert code == 1
        child_pid = _await_pidfile(child_pidfile)
        deadline = time.time() + 5
        while _pid_alive(child_pid) and time.time() < deadline:
            time.sleep(0.05)
        assert not _pid_alive(child_pid), (
            "same-group descendant must be reaped by the group signal (problem-② shape)"
        )

    def test_completed_within_budget_zero_sentinel_exit_passthrough(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        run_dir = tmp_path / "run-ok"
        code = supervisor.supervise_session(
            [str(PY), "-c", "pass"], run_dir=run_dir, deadline_sec=60
        )
        assert code == 0
        assert not (run_dir / supervisor.SENTINEL_NAME).exists()
        record = supervisor.read_outcome(run_dir)
        assert record is not None and record["disposition"] == "completed"
        assert record["session_exit_code"] == 0
        assert record["ended_at"] >= record["started_at"]
        ok, why = supervisor.products_acceptable(run_dir)
        assert ok and why == supervisor.ACCEPT_SUPERVISED_COMPLETED

    def test_nonzero_session_exit_passthrough_and_distrusted(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        run_dir = tmp_path / "run-fail"
        code = supervisor.supervise_session(
            [str(PY), "-c", "raise SystemExit(3)"], run_dir=run_dir, deadline_sec=60
        )
        assert code == 3, "session exit code must pass through untouched"
        assert not (run_dir / supervisor.SENTINEL_NAME).exists()
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_SESSION_FAILED in why

    def test_sentinel_written_before_any_signal(
        self,
        tmp_path: Path,
        pidfiles: list[Path],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # 信号发出前哨兵必须已在案（引擎哨兵先行的时序锁）。
        seen: list[tuple[int, bool]] = []
        real = supervisor._signal_group

        def recorder(pid: int, sig: int) -> None:
            seen.append((sig, (tmp_path / "run-sentinel" / supervisor.SENTINEL_NAME).exists()))
            real(pid, sig)

        monkeypatch.setattr(supervisor, "_signal_group", recorder)
        run_dir = tmp_path / "run-sentinel"
        code = supervisor.supervise_session(
            _stub(tmp_path, pidfiles)[0], run_dir=run_dir, deadline_sec=0.2, grace_sec=0
        )
        assert code == 1
        assert seen, "enforcement must signal the session group"
        first_sig, sentinel_before_signal = seen[0]
        assert first_sig == signal.SIGTERM
        assert sentinel_before_signal, "sentinel must be on file before the first signal"

    def test_grace_env_read_engine_field(
        self, tmp_path: Path, pidfiles: list[Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(supervisor.ENV_KILL_GRACE_SEC, "0")
        code, run_dir, _pidfile = _supervise_stub(tmp_path, pidfiles, deadline=0.2)
        assert code == 1
        record = supervisor.read_outcome(run_dir)
        assert record is not None and record["grace_sec"] == 0

    def test_grace_env_invalid_fails_loud(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(supervisor.ENV_KILL_GRACE_SEC, "soon")
        with pytest.raises(supervisor.SupervisorUnavailable):
            supervisor.kill_grace_sec()
        code = supervisor.main(
            ["--run-dir", "x", "--deadline-sec", "1", "--", str(PY), "-c", "pass"]
        )
        assert code == 2, "invalid grace env must map to fail-loud exit 2 at CLI"

    def test_grace_default_is_engine_ten(self) -> None:
        assert supervisor.ENV_KILL_GRACE_SEC == "LEAD_KILL_GRACE_SEC"
        assert supervisor.DEFAULT_KILL_GRACE_SEC == 10
        assert supervisor.kill_grace_sec() == 10


# ---------------------------------------------------------------------------
# 引擎形制对质（460922c 钉树本机在时实读；不在则跳过）
# ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def _engine_run_lead() -> str | None:
    if not ENGINE_REPO.is_dir():
        return None
    proc = subprocess.run(
        ["git", "-C", str(ENGINE_REPO), "show", f"{ENGINE_PIN}:{ENGINE_PATH}"],
        capture_output=True,
        text=True,
    )
    return proc.stdout if proc.returncode == 0 and proc.stdout else None


class TestEngineConformance:
    def test_engine_termination_sequence_conformance(self) -> None:
        text = _engine_run_lead()
        if text is None:
            pytest.skip(f"engine pin {ENGINE_PIN} not available locally")
        assert 'SENTINEL_FILE="lead-terminated.reason"' in text
        assert 'LEAD_KILL_GRACE_SEC="${LEAD_KILL_GRACE_SEC:-10}"' in text
        term_block = text.split("terminate_bounded()", 1)[1]
        sentinel_pos = term_block.find('printf')
        term_pos = term_block.find("kill -TERM")
        kill_pos = term_block.find("kill -KILL")
        assert 0 <= sentinel_pos < term_pos < kill_pos, (
            "engine shape: sentinel first, then TERM group, then KILL after grace"
        )
        assert 'kill -TERM "-$exec_pid"' in term_block, "negative-PID group signal"
        assert "sleep \"$LEAD_KILL_GRACE_SEC\"" in term_block
        assert 'kill -0 "$exec_pid"' in term_block, "KILL only if still alive after grace"
        assert "哨兵在案" in text and "不采信" in text, "sentinel on file = findings not trusted"

    def test_supervisor_carries_engine_field_names(self) -> None:
        assert supervisor.SENTINEL_NAME.startswith("session-terminated.")
        assert supervisor.ENV_KILL_GRACE_SEC == "LEAD_KILL_GRACE_SEC"
        assert supervisor.DEFAULT_KILL_GRACE_SEC == 10
        assert supervisor.REASON_SOFT_TIMEOUT == "soft_timeout"
        assert supervisor.SUPERVISOR_OUTCOME_VERSION == "session-supervisor.v1"


# ---------------------------------------------------------------------------
# E1 监督者失效面必死样本（终审修正版 · VAL-SUP-002，强制失败优先无回退）
# ---------------------------------------------------------------------------


class TestE1SupervisorFailureFace:
    def test_supervisor_killed_products_distrusted_no_fallback(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        stub_file = tmp_path / "stub.py"
        stub_file.write_text(STUB_SRC, encoding="utf-8")
        pidfile = tmp_path / "stub.pid"
        pidfiles.append(pidfile)
        run_dir = tmp_path / "run-e1"
        sup_src = (
            "import sys\n"
            f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
            "import session_supervisor\n"
            "code = session_supervisor.supervise_session(\n"
            f"    [{str(PY)!r}, '-c', open({str(stub_file)!r}).read(),"
            f" {str(pidfile)!r}, '{STUB_BACKSTOP_SEC}', '0'],\n"
            f"    run_dir={str(run_dir)!r}, deadline_sec=60,\n"
            ")\n"
            "sys.exit(code)\n"
        )
        sup = subprocess.Popen(
            [str(PY), "-c", sup_src],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _await_pidfile(pidfile)
        sup.kill()  # 监督进行中杀死体外监督者本体（SIGKILL，不可挽）
        sup.wait(timeout=10)
        # 体外语义：会话不陪葬（监督者与被执法会话不同进程组）——正因执法
        # 通道已死而会话仍在，产物更不可信（无监督记录＝监督已断）。
        session_pid = int(pidfile.read_text(encoding="utf-8").strip())
        assert _pid_alive(session_pid), "out-of-body: session must survive supervisor death"
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok, "no supervision record → products must not be accepted"
        assert supervisor.RULE_RECORD_MISSING in why
        assert not (run_dir / supervisor.SENTINEL_NAME).exists()
        assert not (run_dir / supervisor.OUTCOME_NAME).exists(), (
            "no fallback path may fabricate a supervision record"
        )

    def test_sentinel_unwritable_enforcement_never_fires(
        self, tmp_path: Path, pidfiles: list[Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        locked = tmp_path / "locked"
        locked.mkdir()
        os.chmod(locked, 0o500)  # owner r-x：哨兵路径不可写
        writable = tmp_path / "elsewhere"
        writable.mkdir()
        try:
            monkeypatch.chdir(locked)
            cmd, _pidfile = _stub(tmp_path, pidfiles)
            with pytest.raises(supervisor.SupervisorUnavailable, match="sentinel write failed"):
                supervisor.supervise_session(
                    cmd,
                    run_dir=Path("."),
                    deadline_sec=0.2,
                    grace_sec=0,
                    stdout_path=writable / "out.log",
                    stderr_path=writable / "err.log",
                )
        finally:
            os.chmod(locked, 0o700)
        # 执法不发生＝无哨兵无记录；产物门拒收（无回退采认）。
        ok, why = supervisor.products_acceptable(locked)
        assert not ok and supervisor.RULE_RECORD_MISSING in why
        assert not (locked / supervisor.SENTINEL_NAME).exists()
        assert not (locked / supervisor.OUTCOME_NAME).exists()

    def test_sentinel_write_failure_raises_fail_loud(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        locked = tmp_path / "locked"
        locked.mkdir()
        os.chmod(locked, 0o500)
        try:
            monkeypatch.chdir(locked)
            with pytest.raises(supervisor.SupervisorUnavailable):
                supervisor.write_sentinel(Path("."), supervisor.REASON_SOFT_TIMEOUT)
        finally:
            os.chmod(locked, 0o700)

    def test_run_dir_uncreatable_fails_loud(
        self, tmp_path: Path, pidfiles: list[Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        blocked = tmp_path / "blocked"
        blocked.mkdir()
        os.chmod(blocked, 0o500)
        try:
            with pytest.raises(supervisor.SupervisorUnavailable, match="run dir not creatable"):
                supervisor.supervise_session(
                    [str(PY), "-c", "pass"],
                    run_dir=blocked / "run",
                    deadline_sec=60,
                )
            code = supervisor.main(
                [
                    "--run-dir", str(blocked / "run-cli"),
                    "--deadline-sec", "60",
                    "--", str(PY), "-c", "pass",
                ]
            )
            assert code == 2, "uncreatable run dir must map to fail-loud exit 2"
        finally:
            os.chmod(blocked, 0o700)
        assert not (blocked / "run-cli").exists(), "refusal must not create the run dir"

    def test_no_command_refuses_loud(self, tmp_path: Path) -> None:
        code = supervisor.main(["--run-dir", str(tmp_path / "r"), "--deadline-sec", "60"])
        assert code == 2

    def test_record_missing_distrusts_products_in_band(self, tmp_path: Path) -> None:
        ok, why = supervisor.products_acceptable(tmp_path / "never-supervised")
        assert not ok and supervisor.RULE_RECORD_MISSING in why

    def test_record_schema_drift_distrusts_products(self, tmp_path: Path) -> None:
        run_dir = tmp_path / "run-drift"
        run_dir.mkdir()
        (run_dir / supervisor.OUTCOME_NAME).write_text(
            json.dumps({"schema_version": "session-supervisor.v0", "disposition": "completed",
                        "session_exit_code": 0}),
            encoding="utf-8",
        )
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_RECORD_DRIFT in why
        (run_dir / supervisor.OUTCOME_NAME).write_text("{not json", encoding="utf-8")
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_RECORD_DRIFT in why

    def test_sentinel_on_file_rejects_products_even_with_valid_record(
        self, tmp_path: Path
    ) -> None:
        run_dir = tmp_path / "run-both"
        run_dir.mkdir()
        (run_dir / supervisor.SENTINEL_NAME).write_text(
            supervisor.REASON_SOFT_TIMEOUT + "\n", encoding="utf-8"
        )
        supervisor.write_outcome(
            run_dir, disposition="terminated", reason=supervisor.REASON_SOFT_TIMEOUT,
            terminated_via="sigterm", session_exit_code=-9,
            started_at=0.0, ended_at=1.0, deadline_sec=1, grace_sec=0,
            fired_at=0.0, sentinel_at=0.0, dead_at=1.0,
        )
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_SENTINEL_ON_FILE in why


# ---------------------------------------------------------------------------
# 超时基座同源（包装器预算面无双轨）
# ---------------------------------------------------------------------------


class TestDeadlineFromCaps:
    def test_deadline_reads_caps_soft_timeout(self) -> None:
        assert supervisor.session_deadline_sec(CAPS_PATH, "worker") == 1100
        assert supervisor.session_deadline_sec(CAPS_PATH, "validator") == 500

    def test_deadline_falls_back_to_droid_wall(self, tmp_path: Path) -> None:
        caps = {
            "meta": {"registry_file": "probe"},
            "seat": {"probe": {"budgets": {"droid_wall_sec": 777}}},
        }
        caps_path = tmp_path / "caps.toml"
        caps_path.write_text(_mini_caps(caps), encoding="utf-8")
        assert supervisor.session_deadline_sec(caps_path, "probe") == 777

    def test_deadline_missing_caps_fails_loud(self, tmp_path: Path) -> None:
        with pytest.raises(run_worker_session.WorkerRefuseLaunch):
            supervisor.session_deadline_sec(tmp_path / "nope.toml", "worker")

    def test_main_role_deadline_from_caps_no_hardcode(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        run_dir = tmp_path / "run-caps"
        code = supervisor.main(
            [
                "--run-dir", str(run_dir),
                "--caps", str(CAPS_PATH),
                "--role", "worker",
                "--grace-sec", "0",
                "--", str(PY), "-c", "pass",
            ]
        )
        assert code == 0
        record = supervisor.read_outcome(run_dir)
        assert record is not None
        assert record["deadline_sec"] == 1100, "deadline must come from caps TOML"
        assert record["grace_sec"] == 0

    def test_main_requires_deadline_or_role(self, tmp_path: Path) -> None:
        code = supervisor.main(
            ["--run-dir", str(tmp_path / "r"), "--", str(PY), "-c", "pass"]
        )
        assert code == 2

    def test_main_missing_caps_with_role_fails_loud(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        cmd, _pidfile = _stub(tmp_path, pidfiles)
        code = supervisor.main(
            [
                "--run-dir", str(tmp_path / "r2"),
                "--caps", str(tmp_path / "nope.toml"),
                "--role", "worker",
                "--", *cmd,
            ]
        )
        assert code == 2
        assert supervisor.read_outcome(tmp_path / "r2") is None


def _mini_caps(caps: dict[str, Any]) -> str:
    """探针树迷你 caps 序列化（只覆盖 session_deadline_sec 消费面）。"""
    lines = ["[meta]", 'registry_file = "probe"', ""]
    for seat, sec in caps["seat"].items():
        lines.append(f"[seat.{seat}.budgets]")
        for k, v in sec["budgets"].items():
            lines.append(f"{k} = {v}")
        lines.append("")
    return "\n".join(lines)

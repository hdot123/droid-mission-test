"""体外执法监督者（wall-v3 skeleton F4 · VAL-SUP-001/002）。

监督者与被执法会话不同进程（体外）：会话由本模块经 setsid 启动
（start_new_session，PGID=PID，进程组可寻），执法通道不依赖被管进程配合
（进程组信号不经会话同意）。终止序列照引擎 run_lead.sh
（infraro-core@460922c src/infra_core/engine/droid_review/run_lead.sh
terminate_bounded）形制逐项对质：

  写哨兵（sentinel-first）→ SIGTERM 进程组（负 PID 组信号）→ 宽限
  （LEAD_KILL_GRACE_SEC，引擎同名字段）→ 仍存活 SIGKILL 进程组。

哨兵在案＝会话产物不采信（强制失败优先）；监督记录缺失＝监督已断
（监督者被杀 / fail-loud 拒绝执法）同样不采信——E1 失效面语义（终审
修正版）：监督者死亡不触发任何回退采认路径，产物门只认「监督完成＋
会话 exit 0＋无哨兵在案」。

体外分层墙定位：本监督者是外层墙（哨兵线，超时基座与包装器同源读
门清单 soft_timeout_sec，缺席回退 droid_wall_sec——无双轨）；包装器
GNU timeout 内层墙（droid_wall_sec，T0 计时面）与平台 job
timeout-minutes 包络各守一层。会话逃逸出内层墙时（59 轮四问题②的
孤儿形态），本监督者按组信号兜底，不依赖会话或包装器进程存活。

判词常量（对齐 caps-gate 判词族口径；只增不改）。
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import run_worker_session

# 生成物 schema 版本（一次定死；演进走同批改锁——read 与 write 共用本常量）。
SUPERVISOR_OUTCOME_VERSION = "session-supervisor.v1"
OUTCOME_NAME = "session-supervisor.outcome.json"
SENTINEL_NAME = "session-terminated.reason"
SESSION_STDOUT_NAME = "session-stdout.log"
SESSION_STDERR_NAME = "session-stderr.log"

# 引擎形制同名字段：run_lead.sh LEAD_KILL_GRACE_SEC（缺省 10 同源）。
ENV_KILL_GRACE_SEC = "LEAD_KILL_GRACE_SEC"
DEFAULT_KILL_GRACE_SEC = 10

# 执法原因（引擎 terminate_bounded 词表；只增不改）。
REASON_SOFT_TIMEOUT = "soft_timeout"

POLL_SEC = 0.1
DEAD_CONFIRM_SLICES = 20
DEAD_CONFIRM_SLICE_SEC = 0.05

RULE_SENTINEL_ON_FILE = "supervisor-sentinel-on-file"
RULE_RECORD_MISSING = "supervisor-record-missing"
RULE_RECORD_DRIFT = "supervisor-record-drift"
RULE_SESSION_FAILED = "supervisor-session-failed"
ACCEPT_SUPERVISED_COMPLETED = "supervised-completed"


class SupervisorUnavailable(RuntimeError):
    """执法通道失效（fail-loud exit 2）：哨兵写失败等环境面，无回退路径。"""


def kill_grace_sec(default: int = DEFAULT_KILL_GRACE_SEC) -> int:
    raw = os.environ.get(ENV_KILL_GRACE_SEC)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise SupervisorUnavailable(
            f"{ENV_KILL_GRACE_SEC} invalid: {raw!r}"
        ) from None
    if value < 0:
        raise SupervisorUnavailable(f"{ENV_KILL_GRACE_SEC} negative: {value}")
    return value


def write_sentinel(run_dir: Path, reason: str) -> float:
    """哨兵先行：执法发生的持久在案证据。写失败＝执法不发生（无信号可发）。

    引擎形制：terminate_bounded 在任何信号之前 printf reason > 哨兵文件；
    哨兵在案＝产物不采信。写失败抛 SupervisorUnavailable（fail-loud），
    调用方绝不回退到「无哨兵执法」。
    """
    path = Path(run_dir) / SENTINEL_NAME
    try:
        path.write_text(f"{reason}\n", encoding="utf-8")
    except OSError as exc:
        raise SupervisorUnavailable(f"sentinel write failed: {path}: {exc}") from None
    return time.time()


def read_sentinel(run_dir: Path) -> str | None:
    try:
        text = (Path(run_dir) / SENTINEL_NAME).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text or None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _signal_group(pid: int, sig: int) -> None:
    # 负 PID 组信号（setsid 形制下 PGID=PID）；组不可寻时直发 PID 兜底
    # （引擎形制 kill -TERM "-$pid" || kill -TERM "$pid" || true）。组信号
    # 不经会话同意：被管进程是否配合不影响执法通道。
    try:
        os.killpg(pid, sig)
    except (ProcessLookupError, PermissionError):
        try:
            os.kill(pid, sig)
        except OSError:
            pass
    except OSError:
        pass


def launch_session(
    cmd: list[str],
    *,
    stdout_path: Path,
    stderr_path: Path,
    cwd: str | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.Popen[str]:
    # setsid 启动（引擎形制 python3 -c 'os.setsid(); os.execvp' 的载体）：
    # 会话落入自有会话/进程组（PGID=PID，负 PID 组可寻），且不与监督者同组
    # ——监督者自身被杀时会话成孤儿而非陪葬（E1 失效面成立的前提）。
    stdout_path = Path(stdout_path)
    stderr_path = Path(stderr_path)
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    with open(stdout_path, "w", encoding="utf-8") as out_f, \
            open(stderr_path, "w", encoding="utf-8") as err_f:
        return subprocess.Popen(
            cmd,
            stdout=out_f,
            stderr=err_f,
            cwd=cwd,
            env=env,
            start_new_session=True,
        )


def terminate_session_group(
    proc: subprocess.Popen[str], run_dir: Path, reason: str, grace_sec: int
) -> dict[str, Any]:
    """终止序列（引擎 run_lead.sh terminate_bounded 形制）。

    哨兵先行（写失败即抛，不发任何信号）→ SIGTERM 组 → 宽限窗内死亡即
    提前确认、满窗仍存活（组内任一成员存活）→ SIGKILL 组。leader 以
    poll() 边确认边收割（僵尸态 os.kill(pid,0) 恒真，killpg 不含僵尸，
    故真死判定＝leader 已收割＋组空）。返回时点剖面：fired_at=T0（超时
    点）/ sentinel_at=T1（哨兵写完成）/ dead_at=T2（进程组真死），供执法
    延迟实测（F5）消费。
    """
    pid = proc.pid

    def leader_gone() -> bool:
        return proc.poll() is not None

    fired_at = time.time()
    sentinel_at = write_sentinel(run_dir, reason)
    _signal_group(pid, signal.SIGTERM)
    # 宽限窗：引擎形制 sleep $LEAD_KILL_GRACE_SEC；窗内进程死亡即提前确认
    # （收割语义），不误入 SIGKILL 分支。
    deadline = time.time() + grace_sec
    via = "sigterm"
    while time.time() < deadline and (not leader_gone() or _group_alive(pid)):
        time.sleep(DEAD_CONFIRM_SLICE_SEC)
    if not leader_gone() or _group_alive(pid):
        _signal_group(pid, signal.SIGKILL)
        via = "sigkill"
    dead_at: float | None = None
    for _ in range(DEAD_CONFIRM_SLICES):
        if leader_gone() and not _group_alive(pid):
            dead_at = time.time()
            break
        time.sleep(DEAD_CONFIRM_SLICE_SEC)
    return {
        "terminated_via": via,
        "fired_at": fired_at,
        "sentinel_at": sentinel_at,
        "dead_at": dead_at,
    }


def write_outcome(run_dir: Path, **fields: Any) -> Path:
    record: dict[str, Any] = {"schema_version": SUPERVISOR_OUTCOME_VERSION}
    record.update(fields)
    path = Path(run_dir) / OUTCOME_NAME
    try:
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        # 监督记录落盘失败＝监督证据面断裂（下一轮产物门将判 record-missing
        # 强制失败）——fail-loud 上抛而非静默吞掉。
        raise SupervisorUnavailable(f"supervision record write failed: {path}: {exc}") from None
    return path


def read_outcome(run_dir: Path) -> dict[str, Any] | None:
    """监督记录读取（缺失/不可解析/schema 漂移一律 None——采认门统一拒收）。"""
    try:
        raw = (Path(run_dir) / OUTCOME_NAME).read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        record = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(record, dict):
        return None
    if record.get("schema_version") != SUPERVISOR_OUTCOME_VERSION:
        return None
    if record.get("disposition") not in ("completed", "terminated"):
        return None
    exit_code = record.get("session_exit_code")
    if not isinstance(exit_code, int) or isinstance(exit_code, bool):
        return None
    return record


def session_deadline_sec(caps_path: Path, role: str) -> int:
    """监督超时基座（与包装器同源无双轨）：读门清单 [seat.<role>.budgets]。

    优先 soft_timeout_sec 哨兵线（引擎「timeout−400s」margin 口径的外层墙），
    缺席回退包装器墙 droid_wall_sec。装载/校验复用包装器实现（牙齿一致），
    门清单面缺失按 WorkerRefuseLaunch fail-loud 上抛。
    """
    caps = run_worker_session.load_caps(Path(caps_path))
    budgets = run_worker_session.seat_section(caps, role).get("budgets")
    soft = budgets.get("soft_timeout_sec") if isinstance(budgets, dict) else None
    if isinstance(soft, int) and not isinstance(soft, bool) and soft > 0:
        return soft
    return run_worker_session.seat_budget_wall_sec(caps, role)


def supervise_session(
    cmd: list[str],
    *,
    run_dir: Path,
    deadline_sec: int,
    grace_sec: int | None = None,
    stdout_path: Path | None = None,
    stderr_path: Path | None = None,
    cwd: str | None = None,
    env: dict[str, str] | None = None,
) -> int:
    """体外监督主循环：launch（setsid）→ 到点执法（哨兵先行终止序列）。

    退出码语义（三态）：0＝监督完成且会话 exit 0（采认面通过）；
    1＝哨兵在案（执法已发生，产物不采信）；会话自身在预算内退出时透传
    其退出码（监督完成但会话失败，产物门按 supervisor-session-failed 拒）；
    2＝环境错误（SupervisorUnavailable，经 main 映射）。
    """
    # 环境面校验先于任何状态创建（fail-loud 不留半态）。
    grace = kill_grace_sec() if grace_sec is None else int(grace_sec)
    run_dir = Path(run_dir)
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SupervisorUnavailable(f"run dir not creatable: {run_dir}: {exc}") from None
    started_at = time.time()
    proc = launch_session(
        cmd,
        stdout_path=stdout_path or run_dir / SESSION_STDOUT_NAME,
        stderr_path=stderr_path or run_dir / SESSION_STDERR_NAME,
        cwd=cwd,
        env=env,
    )
    fire_at = started_at + deadline_sec
    while proc.poll() is None:
        if time.time() >= fire_at:
            term = terminate_session_group(proc, run_dir, REASON_SOFT_TIMEOUT, grace)
            proc.wait()
            write_outcome(
                run_dir,
                disposition="terminated",
                reason=REASON_SOFT_TIMEOUT,
                session_exit_code=proc.returncode,
                started_at=started_at,
                ended_at=time.time(),
                deadline_sec=deadline_sec,
                grace_sec=grace,
                **term,
            )
            return 1
        time.sleep(POLL_SEC)
    write_outcome(
        run_dir,
        disposition="completed",
        reason=None,
        terminated_via=None,
        session_exit_code=proc.returncode,
        started_at=started_at,
        ended_at=time.time(),
        deadline_sec=deadline_sec,
        grace_sec=grace,
    )
    return proc.returncode


def products_acceptable(run_dir: Path) -> tuple[bool, str]:
    """产物采认门（强制失败优先，无回退路径）。

    哨兵在案→不采信；监督记录缺失/漂移→不采（E1：监督者被杀或 fail-loud
    即此面，产物物理在案也拒）；会话非零退出→不采。唯一采认路径＝监督
    完成＋会话 exit 0＋无哨兵在案。
    """
    run_dir = Path(run_dir)
    if (run_dir / SENTINEL_NAME).exists():
        return False, f"{RULE_SENTINEL_ON_FILE}: sentinel on file — products not trusted"
    record = read_outcome(run_dir)
    if record is None:
        if (run_dir / OUTCOME_NAME).exists():
            return False, f"{RULE_RECORD_DRIFT}: supervision record unreadable/schema drift"
        return False, f"{RULE_RECORD_MISSING}: no supervision record — supervision broken, no fallback"
    if record["disposition"] != "completed":
        return False, f"{RULE_SENTINEL_ON_FILE}: supervision record attests enforcement"
    if record["session_exit_code"] != 0:
        return False, f"{RULE_SESSION_FAILED}: session exit {record['session_exit_code']}"
    return True, ACCEPT_SUPERVISED_COMPLETED


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # 手工切分 "--"（argparse 对 REMAINDER/`--` 的行为随版本漂移，此处定死）。
    if "--" in argv:
        cut = argv.index("--")
        head, cmd = argv[:cut], argv[cut + 1:]
    else:
        head, cmd = argv, []
    p = argparse.ArgumentParser(description="out-of-body session enforcement supervisor")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--deadline-sec", type=int)
    p.add_argument("--grace-sec", type=int)
    p.add_argument("--caps", default="docs/specs/foreman-caps.v1.toml")
    p.add_argument("--role")
    p.add_argument("--stdout-path")
    p.add_argument("--stderr-path")
    args = p.parse_args(head)
    if not cmd:
        print("session-supervisor: no session command after -- — refuse", file=sys.stderr)
        return 2
    try:
        deadline = args.deadline_sec
        if deadline is None:
            if not args.role:
                print(
                    "session-supervisor: --deadline-sec or (--caps + --role) required — refuse",
                    file=sys.stderr,
                )
                return 2
            deadline = session_deadline_sec(Path(args.caps), args.role)
        if deadline <= 0:
            raise SupervisorUnavailable(f"deadline must be positive: {deadline}")
        return supervise_session(
            cmd,
            run_dir=Path(args.run_dir),
            deadline_sec=deadline,
            grace_sec=args.grace_sec,
            stdout_path=Path(args.stdout_path) if args.stdout_path else None,
            stderr_path=Path(args.stderr_path) if args.stderr_path else None,
        )
    except (SupervisorUnavailable, run_worker_session.WorkerRefuseLaunch) as exc:
        print(f"session-supervisor fail-loud: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

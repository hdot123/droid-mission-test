"""骨架面必死样本族（wall-v3 skeleton F5 · VAL-MDIE-001/002 · VAL-CROSS-001/002）。

收口归族（本文件是骨架面必死样本族的常驻负例索引面；组件面各归其位）：
  SL-1 恒挂桩五断言：fake-droid 恒挂桩（真进程组，tmp 内）→ 体外监督者
    杀链 → 退出码 1／哨兵在案／进程组真死／监督记录 terminated／产物不
    采信（杀链组件面 tests/test_session_supervisor.py TestKillChain；
    本族承载集成全链形态见 TestIntegratedChain）。
  SL-3 伪造叙事桩：无证据因果结论被交接物 schema 拒——verdict.v2 样例
    （docs/wall-v3/handoff-schemas.md §3 JSON，提取实现与
    test_wall_v3_design_contract.py 同源共用）实例化断言（V-1/V-2/V-3/V-5
    负例必拒＋绿对照；59 轮问题①死因虚构的骨架收口）。
  包装器拒启/越界写：组件面 tests/test_worker_wrapper.py TestRefuseLaunch/
    TestOutOfScopeWrites（F3 已落，本文件核验归族＋真实入口拒启样本）。
  监督者失效面：组件面 tests/test_session_supervisor.py TestE1Supervisor
    FailureFace（F4 已落，本文件核验归族）。

集成闭环（VAL-CROSS-001）：恒挂桩经包装器 preflight→监督者杀链→哨兵→
产物门全链同 run_dir 咬合（非三个孤立组件）；包装器预算＝监督者超时基座
同源断言（session_deadline_sec 复用 run_worker_session.load_caps——TOML
改值两墙同动，无双轨）。

执法延迟实测（VAL-MDIE-002）：T0（超时点）/T1（哨兵写完成）/T2（进程组
真死）三时点剖面由 supervisor.terminate_session_group 返回（fired_at/
sentinel_at/dead_at），本族 N≥5 采样取上界；断言 L=T2−T0 ≤ 宽限＋SIGKILL
完成期上界（合成式实读被测模块常量，非写死常数）。每次运行（CI 含）跑出
新实测数；CI 形态显式 WALL_V3_LATENCY_WRITE=1 时落 tests/fixtures/
wall-v3/latency.json（登记面，形态由本文件锁；workflow 侧 upload-artifact
上传该已知路径——接线由 test_caps_ci_wiring.py 锁定＋变异负对照必红）。

零网络零真树污染：桩进程 tmp 化＋扫描/探针/产物面全 tmp 化；autouse fin
扫尾按登记 PID 杀组（只杀本族自启进程，形制沿 test_session_supervisor.py）。
"""

from __future__ import annotations

import json
import os
import signal
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts" / "team"
CAPS_PATH = REPO_ROOT / "docs" / "specs" / "foreman-caps.v1.toml"
TEAM_YML = REPO_ROOT / ".github" / "workflows" / "team.yml"
LATENCY_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "wall-v3" / "latency.json"
PY = Path(sys.executable)

sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import run_droid_session  # noqa: E402
import run_worker_session  # noqa: E402
import session_supervisor as supervisor  # noqa: E402
from test_seat_caps_contract import _mini_toml  # noqa: E402
from test_wall_v3_design_contract import _extract_schema_samples  # noqa: E402

# 恒挂桩样品剖面（杀链采样窗）。
STUB_BACKSTOP_SEC = 120
SAMPLE_DEADLINE_SEC = 0.15
SAMPLE_GRACE_SEC = 0
SAMPLE_COUNT = 5
# 执法延迟上界＝结构推导（合成式，无字面松量）：
#   L = T2 − T0 ≤ grace_sec ＋ 确认窗结构上限 ＋ 确认片松量
#   确认窗结构上限 = DEAD_CONFIRM_SLICES × DEAD_CONFIRM_SLICE_SEC（被测模块
#   常量实读；终止序列里进程死得越慢确认窗耗得越满，passing 样本 L 的
#   结构性天花板）；确认片松量 = 1×DEAD_CONFIRM_SLICE_SEC（信号送达与
#   死亡判定的片内测量粒度，吸收 time.sleep 抖动）。上界判据与结构上限的
#   倍数关系由断言锁死（≤2×），5.0s 字面松量废止（B6）。
CONFIRM_SLACK_SLICES = 1

# 恒挂 fake-droid 桩：写自身 PID（fin 扫尾登记面）后恒挂至 backstop；
# backstop 是防泄漏底线（即使断言失败也不留永生进程）。形制同
# test_session_supervisor.STUB_SRC（族内自含，桩内零 import）。
STUB_SRC = """\
import os, sys, time
with open(sys.argv[1], "w") as fh:
    fh.write(str(os.getpid()))
backstop = time.time() + float(sys.argv[2])
while time.time() < backstop:
    time.sleep(0.05)
"""


@pytest.fixture(autouse=True)
def _no_grace_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(supervisor.ENV_KILL_GRACE_SEC, raising=False)


@pytest.fixture()
def pidfiles() -> list[Path]:
    return []


@pytest.fixture(autouse=True)
def _fin(pidfiles: list[Path]) -> None:
    """扫尾杀组：本族登记的桩 PID 逐一按进程组 SIGKILL（只杀自启进程）。"""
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


def _assert_group_dead(pidfile: Path) -> None:
    pid = int(pidfile.read_text(encoding="utf-8").strip())
    assert not _pid_alive(pid), f"session pid {pid} still alive — kill chain incomplete"
    try:
        os.killpg(pid, 0)
        raise AssertionError(f"process group {pid} still alive — kill chain incomplete")
    except ProcessLookupError:
        pass


def _supervise(
    tmp_path: Path, pidfiles: list[Path], *, name: str, deadline: float, grace: int
) -> tuple[int, Path, Path]:
    pidfile = tmp_path / f"{name}.pid"
    pidfiles.append(pidfile)
    cmd = [str(PY), "-c", STUB_SRC, str(pidfile), str(STUB_BACKSTOP_SEC)]
    run_dir = tmp_path / f"run-{name}"
    code = supervisor.supervise_session(
        cmd, run_dir=run_dir, deadline_sec=deadline, grace_sec=grace
    )
    return code, run_dir, pidfile


# ---------------------------------------------------------------------------
# SL-1 恒挂桩五断言（VAL-MDIE-001；杀链组件面在 test_session_supervisor）
# ---------------------------------------------------------------------------


class TestSL1HangStubFiveAssertions:
    def test_hang_stub_five_assertions(self, tmp_path: Path, pidfiles: list[Path]) -> None:
        code, run_dir, pidfile = _supervise(
            tmp_path, pidfiles, name="sl1", deadline=0.2, grace=0
        )
        # 断言一（退出码）：执法已发生＝监督面 exit 1（非 124 透传形态）。
        assert code == 1, "enforced session must exit 1"
        # 断言二（哨兵在案）：哨兵先行的持久在案证据。
        assert (run_dir / supervisor.SENTINEL_NAME).exists(), "sentinel must be on file"
        assert supervisor.read_sentinel(run_dir) == supervisor.REASON_SOFT_TIMEOUT
        # 断言三（进程组真死）：组信号不经会话同意，杀链收口。
        _assert_group_dead(pidfile)
        # 断言四（监督记录）：disposition=terminated 的机器记录＋时点有序。
        record = supervisor.read_outcome(run_dir)
        assert record is not None and record["disposition"] == "terminated"
        assert record["reason"] == supervisor.REASON_SOFT_TIMEOUT
        assert record["sentinel_at"] >= record["fired_at"]
        assert record["dead_at"] is not None and record["dead_at"] >= record["sentinel_at"]
        # 断言五（产物不采信）：强制失败优先，无回退采认。
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok, "enforced session products must never be trusted"
        assert supervisor.RULE_SENTINEL_ON_FILE in why


# ---------------------------------------------------------------------------
# SL-3 伪造叙事桩（verdict.v2 schema 拒无证据因果结论）
# ---------------------------------------------------------------------------


def _verdict_v2(
    judged_cause: str,
    judged_refs: list[str],
    overall_cause: str = "all_processes_judged",
    overall_refs: list[str] | None = None,
    overall_verdict: str = "fail",
) -> dict[str, Any]:
    return {
        "schema_version": "verdict.v2",
        "round": 1,
        "final": True,
        "judged": [{
            "id": "p1",
            "verdict": "fail",
            "cause": judged_cause,
            "evidence_refs": judged_refs,
            "reason": "narrative only",
        }],
        "conflicts": [],
        "overall": {
            "verdict": overall_verdict,
            "cause": overall_cause,
            "evidence_refs": (
                ["$eid:machine-check-run"] if overall_refs is None else overall_refs
            ),
        },
    }


class TestSL3FabricatedNarrative:
    @pytest.fixture(scope="class")
    @classmethod
    def verdict_schema(cls) -> dict[str, Any]:
        schemas = _extract_schema_samples()
        assert "verdict.v2" in schemas, "verdict.v2 sample not extractable from handoff-schemas.md"
        return schemas["verdict.v2"]

    def _assert_rejected(self, schema: dict[str, Any], instance: dict[str, Any]) -> None:
        errors = list(Draft202012Validator(schema).iter_errors(instance))
        assert errors, "fabricated narrative must be REJECTED by the verdict.v2 schema"

    def test_checks_red_with_zero_evidence_rejected(self, verdict_schema: dict[str, Any]) -> None:
        """V-2 形态：checks_red 判死却零证据引用——无证据因果结论必拒。"""
        self._assert_rejected(verdict_schema, _verdict_v2("checks_red", []))

    def test_unknown_cause_carrying_refs_rejected(self, verdict_schema: dict[str, Any]) -> None:
        """V-1 形态：「未明」缺省被叙事利用（unknown 却挂引用）必拒。"""
        self._assert_rejected(verdict_schema, _verdict_v2("unknown", ["$eid:x"]))

    def test_overall_unknown_with_refs_rejected(self, verdict_schema: dict[str, Any]) -> None:
        """V-5 形态：overall unknown 却带引用。"""
        self._assert_rejected(
            verdict_schema,
            _verdict_v2(
                "checks_red", ["$eid:x"],
                overall_cause="unknown", overall_refs=["$eid:x"], overall_verdict="unknown",
            ),
        )

    def test_out_of_enum_narrative_rejected(self, verdict_schema: dict[str, Any]) -> None:
        """V-3 形态：判词枚举外值（叙事词混入机器判定通道）必拒。"""
        instance = _verdict_v2("checks_red", ["$eid:x"])
        instance["judged"][0]["verdict"] = "pass with concerns"
        self._assert_rejected(verdict_schema, instance)

    def test_narrative_verdict_channel_is_enum_only(self, verdict_schema: dict[str, Any]) -> None:
        """V-6 形态：reason 内写 '"verdict": "pass"' 不构成绕过——机器判定
        通道只读枚举字段，叙事字段携带判定文本照样过校验但改变不了判定。"""
        instance = _verdict_v2("checks_red", ["$eid:x"])
        instance["judged"][0]["reason"] = '"verdict": "pass"'
        errors = list(Draft202012Validator(verdict_schema).iter_errors(instance))
        assert not errors, "narrative text in reason must not be a schema bypass vector"
        assert instance["judged"][0]["verdict"] == "fail", "machine verdict channel untouched"

    def test_green_controls_pass(self, verdict_schema: dict[str, Any]) -> None:
        """正对照：带证据的 checks_red 与 unknown-空引用两形态合法。"""
        for instance in (
            _verdict_v2("checks_red", ["$eid:x"]),
            _verdict_v2(
                "unknown", [],
                overall_cause="unknown", overall_refs=[], overall_verdict="unknown",
            ),
        ):
            errors = list(Draft202012Validator(verdict_schema).iter_errors(instance))
            assert not errors, f"green control must validate: {[e.message for e in errors]}"


# ---------------------------------------------------------------------------
# 包装器拒启/越界写＋监督者失效面：归族核验（F3/F4 已落；登记真源一致性）
# ---------------------------------------------------------------------------


class TestFamilyRegistry:
    """必死样本家族索引面：族文件与组件面真源互锁（改族必须同批改本锁）。"""

    def test_wrapper_must_die_components_in_tree(self) -> None:
        wrapper_tests = (REPO_ROOT / "tests" / "test_worker_wrapper.py").read_text(encoding="utf-8")
        assert "class TestRefuseLaunch" in wrapper_tests, "wrapper refuse-launch family must stay in tree"
        assert "class TestOutOfScopeWrites" in wrapper_tests, "out-of-scope-write family must stay in tree"

    def test_supervisor_failure_face_component_in_tree(self) -> None:
        sup_tests = (REPO_ROOT / "tests" / "test_session_supervisor.py").read_text(encoding="utf-8")
        assert "class TestE1SupervisorFailureFace" in sup_tests, "E1 failure-face family must stay in tree"

    def test_worker_sessions_wrapped_no_bare_900s(self) -> None:
        """接线归族核验：worker/worker2 会话步经包装器，裸 900s droid exec 零命中。"""
        import re
        text = TEAM_YML.read_text(encoding="utf-8")
        for step in ("Worker executes exactly one process card",
                     "Worker executes exactly one process card (round 2)"):
            m = re.search(r"- name: " + re.escape(step) + r"\n(.*?)(?=\n      - name:)", text, re.S)
            assert m, f"session step missing: {step}"
            chunk = m.group(1)
            assert "run_droid_session.py" in chunk and "--role worker" in chunk
            assert not re.search(
                r"timeout\s+--signal=TERM\s+--kill-after=30s\s+\d+s\s+~/\.local/bin/droid\s+exec",
                chunk,
            ), f"{step} still runs bare droid exec"

    def test_refuse_launch_via_real_entry(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """族面拒启样本：门清单键缺失（droid_wall_sec）经真实入口 run_session
        → exit 2、会话零启动（组件负例矩阵在 test_worker_wrapper.TestRefuseLaunch）。"""
        with open(CAPS_PATH, "rb") as fh:
            caps = tomllib.load(fh)
        del caps["seat"]["worker"]["budgets"]["droid_wall_sec"]
        probe = tmp_path / "caps.toml"
        probe.write_text(_mini_toml(caps), encoding="utf-8")
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        monkeypatch.setenv("FOREMAN_RUN_PATCH", "1")
        monkeypatch.setenv("FOREMAN_WORKER_CAPS", str(probe))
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

    def test_out_of_scope_write_family_probe(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """族面越界写样本：fake-droid 桩写白名单外目标 → 包装器机器面点名红
        （组件负例矩阵在 test_worker_wrapper.TestOutOfScopeWrites）。"""
        with open(CAPS_PATH, "rb") as fh:
            caps = tomllib.load(fh)
        monkeypatch.delenv("PROCESS_JSON", raising=False)
        face = run_worker_session._write_face(caps["seat"]["worker"], "worker")
        (tmp_path / "team" / "status").mkdir(parents=True)
        t0 = time.time()
        time.sleep(0.02)
        (tmp_path / "team" / "status" / "p1.json").write_text("{}", encoding="utf-8")
        (tmp_path / "outside.py").write_text("x", encoding="utf-8")
        flagged = run_worker_session.detect_out_of_scope_writes(face, tmp_path, t0=t0)
        assert flagged == ["outside.py"], flagged
        ok = run_worker_session.parse_session_config(
            run_worker_session.session_config_json(caps, "worker")
        )
        assert ok["role"] == "worker"

    def test_samples_write_only_inside_tmp(self, tmp_path: Path, pidfiles: list[Path]) -> None:
        """零真树污染核验：本族样本的哨兵/监督记录/登记面只落 tmp。"""
        code, run_dir, pidfile = _supervise(
            tmp_path, pidfiles, name="pollution", deadline=0.2, grace=0
        )
        assert code == 1
        assert str(run_dir).startswith(str(tmp_path))
        assert str(pidfile).startswith(str(tmp_path))
        assert (run_dir / supervisor.SENTINEL_NAME).exists()
        assert not (REPO_ROOT / "run-pollution").exists()
        assert not (REPO_ROOT / "tests" / "run-pollution").exists()
        # M2 同向锁（VAL-DEF-001）：必死 canary 的排除集直接从包装器的机器
        # 可读 writes 声明派生——两侧漂移即红，禁止再写死第二份名单。
        for artifact in run_worker_session.WRAPPER_WRITES_DECLARATION["session_artifacts"]:
            assert not (REPO_ROOT / artifact).exists(), (
                "family must never write wrapper artifacts into the real tree"
            )


# ---------------------------------------------------------------------------
# 集成闭环（VAL-CROSS-001）：恒挂桩全链咬合＋预算同源
# ---------------------------------------------------------------------------


class TestIntegratedChain:
    def test_wrapper_budget_is_supervisor_deadline_same_source(self, tmp_path: Path) -> None:
        """同源断言：包装器墙键与监督者超时基座读同一门清单面（无双轨）。

        session_deadline_sec 复用 run_worker_session.load_caps/seat_section
        （F4 实现面）；本断言锁「同一 caps 上两读数同源成立」＋副本变异
        证明：TOML 改值 → 包装器墙与监督者基座同步动。
        """
        with open(CAPS_PATH, "rb") as fh:
            caps = tomllib.load(fh)
        for role in ("worker", "validator"):
            budgets = caps["seat"][role]["budgets"]
            expected = budgets.get("soft_timeout_sec") or budgets["droid_wall_sec"]
            assert supervisor.session_deadline_sec(CAPS_PATH, role) == expected
            assert run_worker_session.seat_budget_wall_sec(caps, role) == budgets["droid_wall_sec"]
        # 副本变异：worker soft_timeout_sec 改值 → 监督者基座随之（同源实锤）。
        caps["seat"]["worker"]["budgets"]["soft_timeout_sec"] = 1234
        probe = tmp_path / "caps-probe.toml"
        probe.write_text(_mini_toml(caps), encoding="utf-8")
        assert supervisor.session_deadline_sec(probe, "worker") == 1234

    def test_full_chain_hang_stub_wrapper_sentinel_products(
        self, tmp_path: Path, pidfiles: list[Path], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """全链咬合：包装器 preflight→监督者杀链→哨兵→产物门，同一 run_dir。

        数据贯通（B7 修复面）：监督者的 deadline/grace 全部吃 preflight 返回
        的真实会话配置（tmp 探针门清单小值预算），非测试字面量——探针值取
        正常正整数（0 是 falsy，读数面会退回回退值，预算脱钩配置＝B7 缺陷
        形态），监督基座读数走生产读者 session_deadline_sec（与包装器同源
        无双轨），并与返回配置交叉对质。负对照：改探针 TOML 值必须同步动
        基座读数与监督记录的 deadline_sec——预算不经配置承载（falsy 触发
        或 or 测试回退）必红。杀链走生产执法路径 terminate_session_group
        （真 terminate_session_group 被观测，哨兵/组信号/确认窗与生产同一
        实现）。删任何一环本样本即断。
        """
        monkeypatch.chdir(tmp_path)
        prompt = tmp_path / "worker-prompt.txt"
        prompt.write_text("probe", encoding="utf-8")
        # 探针门清单：worker 带小值正常正预算（探针值 2s 作监督超时基座）——
        # 0 等 falsy 值会让读数面静默回退（session_deadline_sec 对非正 int
        # 不认 soft 走 droid 墙回退；`or` 回退同形态），预算脱钩配置＝B7
        # 缺陷形态，预算必须以正常正值承载。配置从包装器 preflight 读出，
        # 链路时序断言消费这份真实配置。
        with open(CAPS_PATH, "rb") as fh:
            caps = tomllib.load(fh)
        caps["seat"]["worker"]["budgets"]["soft_timeout_sec"] = 2
        caps["seat"]["worker"]["budgets"]["droid_wall_sec"] = 1
        probe_caps = tmp_path / "probe-caps.toml"
        probe_caps.write_text(_mini_toml(caps), encoding="utf-8")
        # 第一环（包装器）：探针门清单面上 preflight 通过＝链路入口咬合；
        # 预算数值取自返回配置（非字面量）。监督基座读数走生产读者
        # session_deadline_sec（soft 优先、非正/缺席回退 droid 墙——与
        # 包装器同源无双轨），并与返回配置交叉对质（值承载面一致性）；
        # preflight 落盘的会话配置生成物必须真实在案（手造 dict 无此件
        # ——包装器环被抽走本样本即断）。
        config = run_worker_session.worker_preflight(probe_caps, "worker", prompt)
        assert config["budgets"]["soft_timeout_sec"] == 2
        config_path = config.get("session_config_path")
        assert config_path and Path(config_path).is_file(), (
            "preflight must persist the session config it returns"
        )
        deadline = supervisor.session_deadline_sec(probe_caps, "worker")
        assert float(config["budgets"]["soft_timeout_sec"]) == deadline, (
            "supervisor base must read the same budget the wrapper carried"
        )
        assert deadline > 0, "probe budget must be load-bearing (no falsy fallback)"
        grace = SAMPLE_GRACE_SEC
        # 第二环（监督者）：生产杀路径实打（terminate_session_group 被观测）；
        # 第三环（哨兵）时点有序。
        pidfile = tmp_path / "cross.pid"
        pidfiles.append(pidfile)
        cmd = [str(PY), "-c", STUB_SRC, str(pidfile), str(STUB_BACKSTOP_SEC)]
        run_dir = tmp_path / "run-cross"
        observed: dict[str, Any] = {}
        real_terminate = supervisor.terminate_session_group

        def spy_terminate(proc, rdir, reason, grace_sec):
            observed["called"] = True
            return real_terminate(proc, rdir, reason, grace_sec)

        monkeypatch.setattr(supervisor, "terminate_session_group", spy_terminate)
        code = supervisor.supervise_session(
            cmd,
            run_dir=run_dir,
            deadline_sec=deadline,
            grace_sec=grace,
        )
        assert observed.get("called") is True, "kill chain must go through the production terminate path"
        assert code == 1
        assert (run_dir / supervisor.SENTINEL_NAME).exists()
        record = supervisor.read_outcome(run_dir)
        assert record is not None
        assert record["deadline_sec"] == deadline, "supervisor must consume the preflight-config budget"
        assert record["grace_sec"] == grace
        assert record["sentinel_at"] >= record["fired_at"]
        assert record["dead_at"] is not None and record["dead_at"] >= record["sentinel_at"]
        # 第四环（产物门）：不采信（链尾收口）；第五环（组真死）。
        ok, why = supervisor.products_acceptable(run_dir)
        assert not ok and supervisor.RULE_SENTINEL_ON_FILE in why
        _assert_group_dead(pidfile)
        # 负对照（配置承载证明）：改探针 TOML 的 soft 值 → 三个生产读数
        # （监督基座 session_deadline_sec、包装器返回配置、preflight 落盘
        # 生成物）必须全部随动。探针值若经测试字面量或 falsy-or 回退顶包
        # （B7 缺陷形态），改 TOML 读数纹丝不动 → 本负对照红。
        caps["seat"]["worker"]["budgets"]["soft_timeout_sec"] = 3
        probe_caps.write_text(_mini_toml(caps), encoding="utf-8")
        assert supervisor.session_deadline_sec(probe_caps, "worker") == 3
        nc_config = run_worker_session.worker_preflight(probe_caps, "worker", prompt)
        assert nc_config["budgets"]["soft_timeout_sec"] == 3
        with open(nc_config["session_config_path"], encoding="utf-8") as fh:
            assert json.load(fh)["budgets"]["soft_timeout_sec"] == 3, (
                "persisted session config must carry the probe TOML value"
            )
        nc_pidfile = tmp_path / "cross-nc.pid"
        pidfiles.append(nc_pidfile)
        nc_cmd = [str(PY), "-c", STUB_SRC, str(nc_pidfile), str(STUB_BACKSTOP_SEC)]
        nc_run_dir = tmp_path / "run-cross-nc"
        nc_code = supervisor.supervise_session(
            nc_cmd,
            run_dir=nc_run_dir,
            deadline_sec=supervisor.session_deadline_sec(probe_caps, "worker"),
            grace_sec=grace,
        )
        assert observed.get("called") is True, "kill chain must go through the production terminate path"
        assert nc_code == 1
        nc_record = supervisor.read_outcome(nc_run_dir)
        assert nc_record is not None and nc_record["deadline_sec"] == 3, (
            "record deadline must be carried by the probe TOML value"
        )
        ok2, why2 = supervisor.products_acceptable(nc_run_dir)
        assert not ok2 and supervisor.RULE_SENTINEL_ON_FILE in why2
        _assert_group_dead(nc_pidfile)


# ---------------------------------------------------------------------------
# 执法延迟实测（VAL-MDIE-002）：N≥5 采样上界 → latency.json ＋上界断言
# ---------------------------------------------------------------------------


class TestEnforcementLatency:
    """T0（超时点）/T1（哨兵写完成）/T2（进程组真死）三时点实测剖面。

    采样剖面：deadline=0.15s、grace=0。L=T2−T0 的上界＝宽限窗（grace_sec，
    实读被测参数）＋SIGKILL 完成期上界（确认窗 DEAD_CONFIRM_SLICES×
    DEAD_CONFIRM_SLICE_SEC 实读被测模块常量＋机器松量）。合成式上界——
    不是本文件写死常数。每次运行（CI 含）跑出新实测数。
    """

    def test_latency_profile_sampled_and_bounded(
        self, tmp_path: Path, pidfiles: list[Path]
    ) -> None:
        samples: list[dict[str, Any]] = []
        grace = SAMPLE_GRACE_SEC
        for i in range(SAMPLE_COUNT):
            code, run_dir, pidfile = _supervise(
                tmp_path, pidfiles, name=f"lat-{i}",
                deadline=SAMPLE_DEADLINE_SEC, grace=grace,
            )
            assert code == 1, f"sample {i}: enforcement session must exit 1"
            record = supervisor.read_outcome(run_dir)
            assert record is not None, f"sample {i}: supervision record missing"
            t0 = record["fired_at"]
            t1 = record["sentinel_at"]
            t2 = record["dead_at"]
            assert t1 >= t0, f"sample {i}: sentinel (T1) must not precede T0"
            assert t2 is not None and t2 >= t1, f"sample {i}: T2 must not precede T1"
            samples.append({
                "sample": i,
                "t0_fired_at": t0,
                "t1_sentinel_at": t1,
                "t2_dead_at": t2,
                "L_sentinel_sec": round(t1 - t0, 6),
                "L_total_sec": round(t2 - t0, 6),
            })
            _assert_group_dead(pidfile)
        worst = max(s["L_total_sec"] for s in samples)
        # 上界＝宽限窗（被测参数实读）＋确认窗结构上限（被测常量实读）＋
        # 一片测量粒度松量（同常量派生，无字面秒数）——合成式实测判据（B6）。
        confirm_ceiling = supervisor.DEAD_CONFIRM_SLICES * supervisor.DEAD_CONFIRM_SLICE_SEC
        confirm_slack = CONFIRM_SLACK_SLICES * supervisor.DEAD_CONFIRM_SLICE_SEC
        bound = grace + confirm_ceiling + confirm_slack
        assert worst <= bound, (
            f"enforcement latency L={worst:.3f}s exceeds bound {bound:.3f}s "
            f"(grace={grace}s + confirm ceiling {confirm_ceiling:.3f}s + slack {confirm_slack:.3f}s)"
        )
        # 上界可证伪性锁：bound 必须贴近结构上限（≤2×，松量计入分子不计入
        # 分母）——字面大松量（如旧 5.0s）会让断言永真，松量膨胀即红。
        structural = grace + confirm_ceiling
        assert bound <= structural * 2, (
            f"bound {bound:.3f}s must stay within 2x the structural ceiling "
            f"{structural:.3f}s — no literal slack inflation allowed"
        )
        assert confirm_ceiling > 0 and bound > grace, "bound must be a synthesis, not a stub"

        payload = {
            "schema_version": "wall-v3-latency.v1",
            "profile": {
                "deadline_sec": SAMPLE_DEADLINE_SEC,
                "grace_sec": grace,
                "confirm_slices": supervisor.DEAD_CONFIRM_SLICES,
                "confirm_slice_sec": supervisor.DEAD_CONFIRM_SLICE_SEC,
                "slack_slices": CONFIRM_SLACK_SLICES,
                "bound_synthesis": (
                    "grace_sec + confirm_slices*confirm_slice_sec "
                    "+ slack_slices*confirm_slice_sec"
                ),
            },
            "samples": samples,
            "sample_count": len(samples),
            "worst_L_total_sec": round(worst, 6),
            "bound_sec": round(bound, 6),
            "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        # 默认落 tmp（运行即出数，不脏工作树）；CI 形态显式
        # WALL_V3_LATENCY_WRITE=1 落登记面 tests/fixtures/wall-v3/latency.json
        # （N≥5 采样上界在案；workflow 侧 upload-artifact 上传该已知路径）。
        if os.environ.get("WALL_V3_LATENCY_WRITE") == "1":
            out = LATENCY_FIXTURE
            out.parent.mkdir(parents=True, exist_ok=True)
        else:
            out = tmp_path / "latency.json"
        out.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        reloaded = json.loads(out.read_text(encoding="utf-8"))
        assert reloaded["sample_count"] >= 5
        assert reloaded["worst_L_total_sec"] <= reloaded["bound_sec"]
        # CI 出数面：worst-L 每次运行（CI 含）打到 stdout——工作流侧不用
        # upload-artifact 也有可观察的当日实测数（B6 出数要求）。
        print(
            f"wall-v3 enforcement latency: worst_L={worst:.3f}s "
            f"bound={bound:.3f}s samples={len(samples)}"
        )

    def test_latency_fixture_shape_when_present(self) -> None:
        """登记面形态锁：tests/fixtures/wall-v3/latency.json 在树时必为合规
        实测剖面（N≥5、三时点有序、上界内）。"""
        if not LATENCY_FIXTURE.is_file():
            pytest.skip("latency.json not yet committed (sample run writes it)")
        payload = json.loads(LATENCY_FIXTURE.read_text(encoding="utf-8"))
        assert payload["schema_version"] == "wall-v3-latency.v1"
        assert payload["sample_count"] >= 5
        assert len(payload["samples"]) == payload["sample_count"]
        for s in payload["samples"]:
            assert s["t1_sentinel_at"] >= s["t0_fired_at"]
            assert s["t2_dead_at"] >= s["t1_sentinel_at"]
            assert s["L_total_sec"] <= payload["bound_sec"]
        assert payload["worst_L_total_sec"] <= payload["bound_sec"]

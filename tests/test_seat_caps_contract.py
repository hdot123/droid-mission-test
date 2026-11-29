"""foreman-caps.v1.toml 契约锁（骨架批 F2 · VAL-CAPS-001/002）。

schema 一次定死＋同批改锁：本文件硬编码的席位集/键集常量与
docs/specs/foreman-caps.v1.toml 的 [lock] 登记面逐一相等——增删席位或键必须
同批改本测试（禁止二改 schema 单边漂移）。判词族常量与守卫本体同源对质
（check_seat_caps.RULE_*，只增不改）。

负对照不靠临时改真树文件（照引擎 test_module_capabilities_contract 形制）：
把登记文件解析成 dict 后在内存中做最小变异，喂给与生产守卫同一套校验函数
（check_seat_caps.validate_caps）——牙齿与真实检查完全一致。守卫实跑负例走
--probe-root tmp 探针树／--changes 内存变更集，零真树污染。
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CAPS_PATH = REPO_ROOT / "docs/specs/foreman-caps.v1.toml"
GUARD = REPO_ROOT / "scripts/team/check_seat_caps.py"
# 守卫实跑＝同解释器子进程（pytest 以 venv python 启动时 sys.executable 即 venv）。
PY = Path(sys.executable)

# ---------------------------------------------------------------------------
# schema 键集（一次定死；改登记 schema 必须同批改这里）
# ---------------------------------------------------------------------------

SEAT_IDS = ["lead", "worker", "prep", "validator", "replan", "assemble", "recorder"]
GATE_IDS = ["env-check"]
SEAT_KEYS = {
    "entry",
    "api",
    "guard_test",
    "events_consumed",
    "events_produced",
    "artifacts",
    "state_reads",
    "local_uses",
    "probes",
    "callers",
    "authorization",
    "verification",
    "budgets",
}
GATE_KEYS = {
    "entry",
    "permissions",
    "outputs",
    "credential_face",
    "checks",
    "wall_face",
    "probes",
    "budgets_note",
    "budgets",
}
AUTHORIZATION_KEYS = {"governance_face", "audit_face", "token_scope"}
VERIFICATION_KEYS = {"contract_tests", "probes", "probe_notes"}
TOP_LEVEL_KEYS = {"schema_version", "meta", "guard", "lock", "seat", "gate"}
META_KEYS = {
    "registry_file",
    "outcomes_face",
    "form_basis",
    "key_registry_note",
    "caps_guard",
}
GUARD_KEYS = {"wrapper_runner", "registry_face_files", "wrapper_mandate"}
LOCK_KEYS = {
    "seat_ids",
    "gate_ids",
    "seat_keys",
    "gate_keys",
    "authorization_keys",
    "verification_keys",
    "budget_keys",
    "budget_invariants",
}
# 门面 budgets 键集走 budget_keys 的 "gate:<id>" 前缀单源（守卫派生消费），不设平行表。
# budgets 键集逐席锁定（值域＝seat-gates §2 段样例；C1 迁移后键名口径）。
BUDGET_KEYS = {
    "lead": {"droid_wall_sec", "job_timeout_min", "soft_timeout_formula", "soft_timeout_sec"},
    "worker": {
        "droid_wall_sec",
        "job_timeout_min",
        "soft_timeout_formula",
        "soft_timeout_sec",
        "first_persist_sec",
        "verify_step_timeout_sec",
        "note",
    },
    "prep": {"pytest_timeout_sec", "checks_timeout_sec", "job_timeout_min"},
    "validator": {
        "droid_wall_sec",
        "adopt_reserve_sec",
        "job_timeout_min",
        "soft_timeout_formula",
        "soft_timeout_sec",
        "first_persist_sec",
    },
    "replan": {"droid_wall_sec", "job_timeout_min", "soft_timeout_formula", "soft_timeout_sec"},
    "assemble": {"job_timeout_min"},
    "recorder": {"note"},
    "gate:env-check": {"job_timeout_min"},
}
# 预算值锁（终值一次定死；seat-gates §2 样例与 C1 三值一致契约同源）。
BUDGET_VALUES: dict[tuple[str, str], int] = {
    ("lead", "droid_wall_sec"): 600,
    ("lead", "job_timeout_min"): 15,
    ("lead", "soft_timeout_sec"): 500,
    ("worker", "droid_wall_sec"): 900,
    ("worker", "job_timeout_min"): 25,
    ("worker", "soft_timeout_sec"): 1100,
    ("worker", "first_persist_sec"): 60,
    ("worker", "verify_step_timeout_sec"): 300,
    ("prep", "pytest_timeout_sec"): 600,
    ("prep", "checks_timeout_sec"): 300,
    ("prep", "job_timeout_min"): 20,
    ("validator", "droid_wall_sec"): 480,
    ("validator", "adopt_reserve_sec"): 120,
    ("validator", "job_timeout_min"): 15,
    ("validator", "soft_timeout_sec"): 500,
    ("validator", "first_persist_sec"): 60,
    ("replan", "droid_wall_sec"): 480,
    ("replan", "job_timeout_min"): 15,
    ("replan", "soft_timeout_sec"): 500,
    ("assemble", "job_timeout_min"): 10,
    ("gate:env-check", "job_timeout_min"): 5,
}
# 包装器强制面（F3 接线入册：全四会话席——worker2 为 worker 席第二轮，
# 单独一行同表锁定；增删须同批改 TOML 的 [guard.wrapper_mandate]）。
MANDATE_SEATS = {"lead", "validator", "replan", "worker", "worker2"}
SCHEMA_VERSION = 1

RULE_CAPS_SCHEMA_DRIFT = "caps-schema-drift"
RULE_SEAT_UNKNOWN_KEY = "seat-unknown-key"
RULE_SEAT_MISSING_KEY = "seat-missing-key"
RULE_BUDGET_INVARIANT = "budget-invariant-violation"
RULE_BARE_DROID_EXEC = "bare-droid-exec"
RULE_WALL_REGISTRY_CHANGE_UNDECLARED = "wall-registry-change-undeclared"
RULE_WRAPPER_BYPASS = "wrapper-bypass"
RULE_FAMILY = {
    RULE_CAPS_SCHEMA_DRIFT,
    RULE_SEAT_UNKNOWN_KEY,
    RULE_SEAT_MISSING_KEY,
    RULE_BUDGET_INVARIANT,
    RULE_BARE_DROID_EXEC,
    RULE_WALL_REGISTRY_CHANGE_UNDECLARED,
    RULE_WRAPPER_BYPASS,
}


def _load_caps() -> dict[str, Any]:
    with open(CAPS_PATH, "rb") as f:
        return tomllib.load(f)


def _run_guard(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PY), str(GUARD), *args],
        capture_output=True,
        text=True,
        cwd=str(cwd or REPO_ROOT),
        timeout=120,
    )


def _rule_of(line: str) -> str:
    return line.split(":", 1)[0].strip()


@pytest.fixture(scope="module")
def caps() -> dict[str, Any]:
    return _load_caps()


# ---------------------------------------------------------------------------
# 解析＋顶层形制
# ---------------------------------------------------------------------------


class TestCapsTomlParses:
    def test_tomllib_parses(self, caps: dict[str, Any]) -> None:
        assert caps, "registry must parse to a non-empty table"

    def test_top_level_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps) == TOP_LEVEL_KEYS, (
            f"顶层键集漂移（schema 一次定死，改键须同批改本测试）: {set(caps) ^ TOP_LEVEL_KEYS}"
        )

    def test_schema_version_locked(self, caps: dict[str, Any]) -> None:
        assert caps["schema_version"] == SCHEMA_VERSION

    def test_meta_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["meta"]) == META_KEYS
        assert caps["meta"]["registry_file"] == "docs/specs/foreman-caps.v1.toml"
        assert caps["meta"]["caps_guard"] == "scripts/team/check_seat_caps.py"

    def test_guard_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["guard"]) == GUARD_KEYS
        assert caps["guard"]["wrapper_runner"] == "run_droid_session.py"
        assert set(caps["guard"]["wrapper_mandate"]) == MANDATE_SEATS

    def test_declaration_line_present(self) -> None:
        text = CAPS_PATH.read_text(encoding="utf-8")
        assert any(
            line.strip().startswith("#") and "wall-registry-change: true" in line
            for line in text.splitlines()
        ), "registry-face file must carry the wall-registry-change declaration line"


class TestLockFaceAgreesWithHardcodedLocks:
    """[lock] 登记面 ↔ 本测试硬编码锁：双向相等（三方互锁的测试侧锚）。"""

    def test_lock_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["lock"]) == LOCK_KEYS

    def test_seat_ids_locked(self, caps: dict[str, Any]) -> None:
        assert caps["lock"]["seat_ids"] == SEAT_IDS, "席位集漂移（增删席须同批改本测试）"
        assert set(caps["seat"]) == set(SEAT_IDS)

    def test_gate_ids_locked(self, caps: dict[str, Any]) -> None:
        assert caps["lock"]["gate_ids"] == GATE_IDS
        assert set(caps["gate"]) == set(GATE_IDS)

    def test_seat_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["lock"]["seat_keys"]) == SEAT_KEYS

    def test_gate_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["lock"]["gate_keys"]) == GATE_KEYS

    def test_authorization_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["lock"]["authorization_keys"]) == AUTHORIZATION_KEYS

    def test_verification_keys_locked(self, caps: dict[str, Any]) -> None:
        assert set(caps["lock"]["verification_keys"]) == VERIFICATION_KEYS

    def test_budget_keys_per_seat_locked(self, caps: dict[str, Any]) -> None:
        declared = caps["lock"]["budget_keys"]
        assert set(declared) == set(BUDGET_KEYS), f"budget 键席位面漂移: {set(declared) ^ set(BUDGET_KEYS)}"
        for seat, keys in BUDGET_KEYS.items():
            assert set(declared[seat]) == keys, f"[lock.budget_keys].{seat} 键集漂移"


class TestSeatSections:
    def test_every_seat_has_twelve_keys_plus_budgets(self, caps: dict[str, Any]) -> None:
        for seat in SEAT_IDS:
            sec = caps["seat"][seat]
            assert set(sec) == SEAT_KEYS, f"[seat.{seat}] 键集漂移: {set(sec) ^ SEAT_KEYS}"

    def test_authorization_subkeys(self, caps: dict[str, Any]) -> None:
        for seat in SEAT_IDS:
            assert set(caps["seat"][seat]["authorization"]) == AUTHORIZATION_KEYS

    def test_verification_subkeys(self, caps: dict[str, Any]) -> None:
        for seat in SEAT_IDS:
            assert set(caps["seat"][seat]["verification"]) == VERIFICATION_KEYS

    def test_gate_section_keys(self, caps: dict[str, Any]) -> None:
        assert set(caps["gate"]["env-check"]) == GATE_KEYS

    def test_budget_values_locked(self, caps: dict[str, Any]) -> None:
        for (seat, key), expected in BUDGET_VALUES.items():
            if seat.startswith("gate:"):
                val = caps["gate"][seat.removeprefix("gate:")]["budgets"].get(key)
            else:
                val = caps["seat"][seat]["budgets"].get(key)
            assert val == expected, f"{seat}.budgets.{key} drifted: {val!r} != {expected}"


class TestRuleFamilyFrozen:
    """判词族常量只增不改：守卫本体常量 ↔ 本测试镜像集合逐一相等。"""

    def test_guard_module_rule_constants(self) -> None:
        sys.path.insert(0, str(REPO_ROOT / "scripts" / "team"))
        import check_seat_caps

        got = {
            check_seat_caps.RULE_CAPS_SCHEMA_DRIFT,
            check_seat_caps.RULE_SEAT_UNKNOWN_KEY,
            check_seat_caps.RULE_SEAT_MISSING_KEY,
            check_seat_caps.RULE_BUDGET_INVARIANT,
            check_seat_caps.RULE_BARE_DROID_EXEC,
            check_seat_caps.RULE_WALL_REGISTRY_CHANGE_UNDECLARED,
            check_seat_caps.RULE_WRAPPER_BYPASS,
        }
        assert got == RULE_FAMILY
        assert set(check_seat_caps.RULE_FAMILIY) == RULE_FAMILY

    def test_budget_invariants_declared(self, caps: dict[str, Any]) -> None:
        invs = caps["lock"]["budget_invariants"]
        ids = [inv["id"] for inv in invs]
        assert ids == [
            "soft-covers-droid-wall",
            "soft-plus-adopt-fits-job-envelope",
            "soft-matches-job-minus-margin",
        ], "不变式清单漂移（增删不变式须同批改本测试）"
        ops = {inv["id"]: inv["op"] for inv in invs}
        assert ops == {
            "soft-covers-droid-wall": "ge",
            "soft-plus-adopt-fits-job-envelope": "le",
            "soft-matches-job-minus-margin": "eq",
        }
        assert invs[0]["applies_to"] == ["validator"], "序约束（soft>=droid）按 F1 契约仅锁 validator"


# ---------------------------------------------------------------------------
# 负对照（内存变异 → 共用 validate_caps；牙齿与守卫一致）
# ---------------------------------------------------------------------------


def _mutated(mutator) -> dict[str, Any]:
    data = copy.deepcopy(_load_caps())
    mutator(data)
    return data


def _rule_lines(errs: list[str]) -> set[str]:
    return {_rule_of(e) for e in errs}


class TestNegativeControls:
    """坏 schema 必红：每例断言判词点名且落预期判据（共用实现）。"""

    def test_baseline_validates_clean(self) -> None:
        sys.path.insert(0, str(REPO_ROOT / "scripts" / "team"))
        import check_seat_caps

        assert check_seat_caps.validate_caps(_load_caps()) == []

    def test_unknown_seat_red(self) -> None:
        import check_seat_caps

        data = _mutated(lambda d: d["seat"].__setitem__("ghost", d["seat"]["prep"]))
        errs = check_seat_caps.validate_caps(data)
        assert _rule_of(errs[0]) == RULE_CAPS_SCHEMA_DRIFT

    def test_missing_seat_red(self) -> None:
        import check_seat_caps

        def _drop(d: dict[str, Any]) -> None:
            del d["seat"]["recorder"]

        errs = check_seat_caps.validate_caps(_mutated(_drop))
        assert any(_rule_of(e) == RULE_SEAT_MISSING_KEY and "recorder" in e for e in errs)

    def test_seat_unknown_key_red(self) -> None:
        import check_seat_caps

        def _add(d: dict[str, Any]) -> None:
            d["seat"]["lead"]["extra_key"] = "x"

        errs = check_seat_caps.validate_caps(_mutated(_add))
        assert any(_rule_of(e) == RULE_SEAT_UNKNOWN_KEY and "extra_key" in e for e in errs)

    def test_seat_missing_key_red(self) -> None:
        import check_seat_caps

        def _drop(d: dict[str, Any]) -> None:
            del d["seat"]["lead"]["state_reads"]

        errs = check_seat_caps.validate_caps(_mutated(_drop))
        assert any(_rule_of(e) == RULE_SEAT_MISSING_KEY and "state_reads" in e for e in errs)

    def test_budgets_unknown_key_red(self) -> None:
        import check_seat_caps

        def _add(d: dict[str, Any]) -> None:
            d["seat"]["validator"]["budgets"]["job_wall_min"] = 12

        errs = check_seat_caps.validate_caps(_mutated(_add))
        assert any(
            _rule_of(e) == RULE_SEAT_UNKNOWN_KEY and "job_wall_min" in e for e in errs
        ), "C1 废键 job_wall_min 潜回 budgets 段必须点名红"

    def test_budget_invariant_violation_red(self) -> None:
        import check_seat_caps

        def _viol(d: dict[str, Any]) -> None:
            d["seat"]["validator"]["budgets"]["soft_timeout_sec"] = 400

        errs = check_seat_caps.validate_caps(_mutated(_viol))
        assert _rule_lines(errs) == {RULE_BUDGET_INVARIANT}
        assert any("soft-matches-job-minus-margin" in e or "soft-covers-droid-wall" in e for e in errs)

    def test_budget_value_drift_red(self) -> None:
        import check_seat_caps

        def _drift(d: dict[str, Any]) -> None:
            # soft 与公式基座 job_timeout_min 之间的不变式由守卫机执法：
            # 拉大 job 墙（=裸跑硬编码方向）即破 soft == job*60-400。
            d["seat"]["worker"]["budgets"]["job_timeout_min"] = 26

        errs = check_seat_caps.validate_caps(_mutated(_drift))
        assert any(
            _rule_of(e) == RULE_BUDGET_INVARIANT and "soft-matches-job-minus-margin" in e
            for e in errs
        ), "worker soft(1100) != job*60-400 失配必须红（900/1500 硬编码面废尽职守）"

    def test_unknown_authorization_key_red(self) -> None:
        import check_seat_caps

        def _add(d: dict[str, Any]) -> None:
            d["seat"]["prep"]["authorization"]["extra_face"] = "x"

        errs = check_seat_caps.validate_caps(_mutated(_add))
        assert any(_rule_of(e) == RULE_SEAT_UNKNOWN_KEY and "extra_face" in e for e in errs)

    def test_unknown_gate_key_red(self) -> None:
        import check_seat_caps

        def _add(d: dict[str, Any]) -> None:
            d["gate"]["env-check"]["extra_gate_key"] = "x"

        errs = check_seat_caps.validate_caps(_mutated(_add))
        assert any(_rule_of(e) == RULE_SEAT_UNKNOWN_KEY and "extra_gate_key" in e for e in errs)

    def test_guard_infrastructure_corruption_fails_loud(self) -> None:
        """[lock] 畸形＝登记正本损坏 → RuntimeError（exit 2 面），不是普通违规。"""
        import check_seat_caps

        with pytest.raises(RuntimeError):
            check_seat_caps.validate_caps(_mutated(lambda d: d.pop("lock")))

    def test_budget_keys_table_drop_fails_loud(self) -> None:
        """删 [lock.budget_keys] 整表＝执法面静默缩水 → RuntimeError（exit 2 面）。"""
        import check_seat_caps

        with pytest.raises(RuntimeError, match="budget_keys"):
            check_seat_caps.validate_caps(_mutated(lambda d: d["lock"].pop("budget_keys")))

    def test_budget_invariants_table_drop_fails_loud(self) -> None:
        """删 [lock.budget_invariants] 整表（含真违规场景）→ RuntimeError（exit 2 面）。

        对照组：不变式表在而值真违规 → budget-invariant-violation exit 1；
        表被删 → 守卫必须 fail-loud 而非降级成「无不变式」静默绿。
        """
        import check_seat_caps

        def _drop_and_violate(d: dict[str, Any]) -> None:
            d["lock"].pop("budget_invariants")
            d["seat"]["validator"]["budgets"]["soft_timeout_sec"] = 400

        with pytest.raises(RuntimeError, match="budget_invariants"):
            check_seat_caps.validate_caps(_mutated(_drop_and_violate))

    @pytest.mark.parametrize(
        ("seat", "key"),
        (
            ("validator", "droid_wall_sec"),
            ("validator", "first_persist_sec"),
            ("validator", "adopt_reserve_sec"),
            ("lead", "job_timeout_min"),
        ),
    )
    def test_budget_key_missing_red(self, seat: str, key: str) -> None:
        """删必填 budget 键 → seat-missing-key（逐键必在场，fail-closed 不静默 clean）。"""
        import check_seat_caps

        def _drop(d: dict[str, Any], s: str = seat, k: str = key) -> None:
            d["seat"][s]["budgets"].pop(k)

        errs = check_seat_caps.validate_caps(_mutated(_drop))
        assert any(
            _rule_of(e) == RULE_SEAT_MISSING_KEY and key in e for e in errs
        ), f"dropping {seat}.budgets.{key} must be red (seat-missing-key): {errs}"

    def test_budget_value_wrong_type_red(self) -> None:
        """budget 值类型错（droid_wall_sec="x"）→ 守卫判 RuntimeError/TypeError 面，
        不静默 clean（调用方落 exit 2）。"""
        import check_seat_caps

        def _drift_type(d: dict[str, Any]) -> None:
            d["seat"]["validator"]["budgets"]["droid_wall_sec"] = "x"

        with pytest.raises((RuntimeError, TypeError)):
            check_seat_caps.validate_caps(_mutated(_drift_type))


# ---------------------------------------------------------------------------
# 守卫实跑（真树 clean＋tmp 探针树负例，零真树污染）
# ---------------------------------------------------------------------------


class TestGuardOnRealTree:
    def test_guard_clean_exit_zero(self) -> None:
        proc = _run_guard()
        assert proc.returncode == 0, f"real tree must be clean:\n{proc.stdout}\n{proc.stderr}"
        assert "clean" in proc.stdout

    def test_guard_json_reports_seats(self) -> None:
        proc = _run_guard("--json")
        assert proc.returncode == 0
        import json

        payload = json.loads(proc.stdout)
        assert payload["summary"]["seats"] == len(SEAT_IDS)
        assert payload["violations"] == []

    def test_guard_is_executable_in_tree(self) -> None:
        """守卫本体的 git 执行位＝100755（VAL-CAPS-002「可执行」锁，防再丢）。

        索引态（git ls-files -s）断言是交付门；HEAD 态在交付 commit 之前
        尚未携带索引位（未提交的 staged 变更不进 ls-tree），故 HEAD 断言
        仅在 HEAD blob 与索引 blob 同 hash（已提交态）时执法——交付后
        两侧必须一致为 100755，权限位回退（round-1 实证形态）即红。
        """
        rel = "scripts/team/check_seat_caps.py"
        idx = subprocess.run(
            ["git", "ls-files", "-s", rel], cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=30,
        )
        head = subprocess.run(
            ["git", "ls-tree", "HEAD", rel], cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=30,
        )
        assert idx.returncode == 0 and head.returncode == 0, "git metadata read failed"
        idx_mode, idx_blob = idx.stdout.split()[:2]
        head_fields = head.stdout.split()
        assert idx_mode == "100755", (
            f"index mode must be 100755 (exec bit), got: {idx.stdout.strip()}"
        )
        if head_fields and head_fields[1] == idx_blob:
            assert head_fields[0] == "100755", (
                f"HEAD mode must be 100755 (exec bit), got: {head.stdout.strip()}"
            )
        # 磁盘执行位（round-3 折入：git 元数据之外，工作区文件必须真能直跑——
        # unstaged chmod 644 曾对全锁隐形，直呼形态 exit 126 才暴露）。
        assert os.access(GUARD, os.X_OK), (
            f"guard must be executable on disk (X_OK): {oct(GUARD.stat().st_mode)}"
        )


class TestGuardNegativeExamples:
    def test_probe_tree_budget_violation_exit_one(self, tmp_path: Path) -> None:
        """探针树故意违规（validator soft 拉破公式）→ exit 1。"""
        import check_seat_caps

        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        real_caps = _load_caps()
        real_caps["seat"]["validator"]["budgets"]["soft_timeout_sec"] = 400
        (root / "docs/specs/foreman-caps.v1.toml").write_text(
            _mini_toml(real_caps), encoding="utf-8"
        )
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 1, f"deliberate violation must be red:\n{proc.stderr}"
        assert RULE_BUDGET_INVARIANT in proc.stderr

    def test_probe_tree_wrapper_bypass_exit_one(self, tmp_path: Path) -> None:
        """mandate 席（lead）声明步换成裸 droid exec → bare-droid-exec 红。"""
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").write_bytes(CAPS_PATH.read_bytes())
        team_text = (
            REPO_ROOT / ".github/workflows/team.yml"
        ).read_text(encoding="utf-8")
        bare = (
            "      - name: Foreman splits the order into process cards\n"
            "        run: |\n"
            "          timeout --signal=TERM --kill-after=30s 900s ~/.local/bin/droid exec --auto high -m probe\n"
        )
        (root / ".github/workflows/team.yml").write_text(bare, encoding="utf-8")
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 1, f"bare-droid probe must be red:\n{proc.stderr}"
        assert RULE_BARE_DROID_EXEC in proc.stderr

    def test_probe_tree_wrapper_bypass_without_runner_exit_one(self, tmp_path: Path) -> None:
        """mandate 席声明步既非包装器也非裸跑形态 → wrapper-bypass 红。"""
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").write_bytes(CAPS_PATH.read_bytes())
        (root / ".github/workflows/team.yml").write_text(
            "      - name: Foreman splits the order into process cards\n"
            "        run: |\n"
            "          echo doing something else\n",
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 1
        assert RULE_WRAPPER_BYPASS in proc.stderr

    def test_missing_registry_exit_two(self, tmp_path: Path) -> None:
        """登记正本缺席＝环境错误 → exit 2 fail-loud（永不静默绿）。"""
        proc = _run_guard("--probe-root", str(tmp_path))
        assert proc.returncode == 2
        assert "environment error" in proc.stderr

    def test_corrupt_registry_exit_two(self, tmp_path: Path) -> None:
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").write_text("[broken\n", encoding="utf-8")
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 2

    def test_registry_path_is_directory_exit_two(self, tmp_path: Path) -> None:
        """登记正本路径是目录（IsADirectoryError）→ exit 2，非 exit 1。"""
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").mkdir()
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 2, f"directory-as-registry must be an environment error:\n{proc.stderr}"
        assert "environment error" in proc.stderr

    def test_missing_changes_file_exit_two(self, tmp_path: Path) -> None:
        """--changes 文件缺席（FileNotFoundError）→ exit 2，非 exit 1。"""
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").write_bytes(CAPS_PATH.read_bytes())
        proc = _run_guard("--probe-root", str(root), "--changes", str(tmp_path / "absent.tsv"))
        assert proc.returncode == 2, f"missing changes file must be an environment error:\n{proc.stderr}"
        assert "environment error" in proc.stderr

    def test_wrong_typed_budget_value_exit_two(self, tmp_path: Path) -> None:
        """budget 值类型错（droid_wall_sec="x"）→ 守卫实跑 exit 2，非 traceback exit 1。"""
        import check_seat_caps

        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        bad = copy.deepcopy(_load_caps())
        bad["seat"]["validator"]["budgets"]["droid_wall_sec"] = "x"
        (root / "docs/specs/foreman-caps.v1.toml").write_text(_mini_toml(bad), encoding="utf-8")
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 2, (
            f"wrong-typed budget value must be an environment error:\n{proc.stderr}"
        )
        assert "environment error" in proc.stderr
        # 共用实现牙齿一致：同函数直接调用也判 RuntimeError/TypeError 面。
        with pytest.raises((RuntimeError, TypeError)):
            check_seat_caps.validate_caps(bad)

    def test_invariants_table_drop_on_probe_tree_exit_two(self, tmp_path: Path) -> None:
        """删不变式表＋真违规并存的探针树 → exit 2 fail-loud（绝不静默 clean）。"""
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        bad = copy.deepcopy(_load_caps())
        bad["lock"].pop("budget_invariants")
        bad["seat"]["validator"]["budgets"]["soft_timeout_sec"] = 400
        (root / "docs/specs/foreman-caps.v1.toml").write_text(_mini_toml(bad), encoding="utf-8")
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 2, (
            f"registry missing its invariants table must fail loud, got:\n{proc.stderr}"
        )

    def test_changeset_undeclared_exit_one(self, tmp_path: Path) -> None:
        """变更集模式：改登记面且变更集无声明行 → 判词红 exit 1。

        探针根内放一份无声明行的登记快照——声明真源＝diff 新增行（R4 收口），
        此处 HEAD 面与工作区面都无声明行，按未声明红。
        """
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        no_decl = "\n".join(
            line
            for line in CAPS_PATH.read_text(encoding="utf-8").splitlines()
            if "wall-registry-change: true" not in line
        )
        (root / "docs/specs/foreman-caps.v1.toml").write_text(no_decl, encoding="utf-8")
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        changes = tmp_path / "changes.txt"
        changes.write_text(
            "M\tdocs/specs/foreman-caps.v1.toml\nM\tscripts/team/other.py\n",
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root), "--changes", str(changes))
        assert proc.returncode == 1
        assert RULE_WALL_REGISTRY_CHANGE_UNDECLARED in proc.stderr

    def test_changeset_declared_clean_zero(self, tmp_path: Path) -> None:
        """内联 --changes-text 声明面：判词绿（声明在案通道，正对照）。"""
        changes = tmp_path / "changes.txt"
        changes.write_text(
            "M\tdocs/specs/foreman-caps.v1.toml\nM\tscripts/team/other.py\n",
            encoding="utf-8",
        )
        proc = _run_guard(
            "--probe-root", str(REPO_ROOT),
            "--changes", str(changes),
            "--changes-text", "note: # wall-registry-change: true",
        )
        assert proc.returncode == 0, f"declared changeset must pass schema+gate:\n{proc.stderr}"

    def test_changeset_declaration_source_is_added_lines(self, tmp_path: Path) -> None:
        """声明判词真源＝diff 新增行（VAL-CI-001 round-1 收口）。

        未声明变更集 touch 全部登记面（四文件都常驻声明行）也必须红——
        文件常驻标记不自动满足本次变更集。git show/diff 面不可得（探针根
        非 git 树）＝零新增行＝零声明，判词按未声明红。
        """
        changes = tmp_path / "changes.txt"
        changes.write_text(
            "M\tdocs/specs/foreman-caps.v1.toml\n"
            "M\tscripts/team/check_seat_caps.py\n"
            "M\t.github/workflows/foreman-wall-ci.yml\n"
            "M\tscripts/team/lint_workflow_budgets.py\n",
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(REPO_ROOT), "--changes", str(changes))
        assert proc.returncode == 1, (
            f"undeclared changeset touching all registered faces must be red "
            f"(resident markers must not auto-satisfy):\n{proc.stderr}"
        )
        assert RULE_WALL_REGISTRY_CHANGE_UNDECLARED in proc.stderr

    def test_changeset_declaration_by_added_line(self, tmp_path: Path) -> None:
        """新增声明行形态：探针 git 树内工作区文件新增声明行 → 判词绿。

        真源迁移的正对照：声明只认「这次 diff 带来了什么」——HEAD 无声明、
        工作区新增 ``# wall-registry-change: true`` 即 declared。
        """
        import subprocess as sp

        root = tmp_path / "probe-git"
        root.mkdir()
        (root / "docs" / "specs").mkdir(parents=True)
        (root / "scripts" / "team").mkdir(parents=True)
        caps_decl_free = "\n".join(
            line for line in CAPS_PATH.read_text(encoding="utf-8").splitlines()
            if "wall-registry-change: true" not in line
        )
        (root / "docs/specs/foreman-caps.v1.toml").write_text(caps_decl_free, encoding="utf-8")
        (root / "scripts/team/other.py").write_text("# other\n", encoding="utf-8")
        env_common = {
            "GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
            "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com",
        }
        def _git(*args: str) -> None:
            sp.run(["git", *args], cwd=str(root), check=True, capture_output=True,
                   env={"PATH": sp.os.environ["PATH"], **env_common})
        _git("init", "-q")
        _git("add", "-A")
        _git("commit", "-qm", "base")
        changes = tmp_path / "changes.txt"
        changes.write_text("M\tdocs/specs/foreman-caps.v1.toml\n", encoding="utf-8")
        # 未声明：HEAD 与工作区都无声明行 → 红
        proc = _run_guard("--probe-root", str(root), "--changes", str(changes))
        assert proc.returncode == 1, f"undeclared must be red:\n{proc.stderr}"
        # 工作区新增声明行（diff 新增行带标记）→ 绿
        caps_path = root / "docs/specs/foreman-caps.v1.toml"
        caps_path.write_text("# wall-registry-change: true\n" + caps_path.read_text(encoding="utf-8"),
                             encoding="utf-8")
        proc = _run_guard("--probe-root", str(root), "--changes", str(changes))
        assert proc.returncode == 0, f"added-line declaration must be green:\n{proc.stderr}"
        # 只删声明行（diff 新增行零标记、常驻面已无标记）→ 红
        caps_path.write_text(caps_decl_free, encoding="utf-8")
        proc = _run_guard("--probe-root", str(root), "--changes", str(changes))
        assert proc.returncode == 1, "marker removed in the diff must not stay declared"

    def test_changeset_nonregistry_face_clean_zero(self, tmp_path: Path) -> None:
        changes = tmp_path / "changes.txt"
        changes.write_text("M\tscripts/team/other.py\nM\tREADME.md\n", encoding="utf-8")
        proc = _run_guard("--probe-root", str(REPO_ROOT), "--changes", str(changes))
        assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------------------
# 探针树 TOML 迷你序列化（负例基建；只覆盖本守卫消费的形态）
# ---------------------------------------------------------------------------


def _bare_key(part: str) -> bool:
    return part.replace("-", "").replace("_", "").isalnum()


def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def _mini_toml(obj: dict[str, Any]) -> str:
    """把 caps dict 序列化回守卫可读的 TOML（探针树负例基建）。

    dict 落子表；纯值列表走单行内联数组；dict 列表走 [[array-of-tables]]
    （[lock.budget_invariants] 面）——覆盖守卫全部消费面。
    """
    lines: list[str] = []

    def key_repr(k: str) -> str:
        return k if _bare_key(k) else f'"{k}"'

    def emit_value(key: str, val: Any) -> None:
        if isinstance(val, list):
            lines.append(f"{key_repr(key)} = [{', '.join(_toml_value(x) for x in val)}]")
        else:
            lines.append(f"{key_repr(key)} = {_toml_value(val)}")

    def emit_table(path: tuple[str, ...], val: dict[str, Any]) -> None:
        scalars = {k: v for k, v in val.items() if not isinstance(v, (dict, list))}
        tables = {k: v for k, v in val.items() if isinstance(v, dict)}
        arrays = {k: v for k, v in val.items() if isinstance(v, list)}
        plain_arrays = {k: v for k, v in arrays.items() if not (v and all(isinstance(x, dict) for x in v))}
        table_arrays = {k: v for k, v in arrays.items() if v and all(isinstance(x, dict) for x in v)}
        lines.append("[" + ".".join(key_repr(p) for p in path) + "]")
        for k, v in scalars.items():
            emit_value(k, v)
        for k, v in plain_arrays.items():
            emit_value(k, v)
        for k, v in tables.items():
            if lines:
                lines.append("")
            emit_table((*path, k), v)
        for k, v in table_arrays.items():
            for item in v:
                if lines:
                    lines.append("")
                lines.append("[[" + ".".join(key_repr(p) for p in (*path, k)) + "]]")
                for ik, iv in item.items():
                    if isinstance(iv, dict):
                        for jk, jv in iv.items():
                            emit_value(f"{ik}.{jk}", jv)
                    else:
                        emit_value(ik, iv)

    top_scalars = {k: v for k, v in obj.items() if not isinstance(v, (dict, list))}
    for k, v in top_scalars.items():
        emit_value(k, v)
    for k, v in obj.items():
        if isinstance(v, dict):
            if lines:
                lines.append("")
            emit_table((k,), v)
    for k, v in obj.items():
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            for item in v:
                if lines:
                    lines.append("")
                lines.append("[[" + key_repr(k) + "]]")
                for ik, iv in item.items():
                    if isinstance(iv, dict):
                        for jk, jv in iv.items():
                            emit_value(f"{ik}.{jk}", jv)
                    else:
                        emit_value(ik, iv)
    return "\n".join(lines) + "\n"


class TestProbeTreeSerializer:
    """负例基建自检：序列化往返必须被守卫原样读回（clean 基线）。"""

    def test_roundtrip_clean(self, tmp_path: Path) -> None:
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "docs/specs/foreman-caps.v1.toml").write_text(_mini_toml(_load_caps()), encoding="utf-8")
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        proc = _run_guard("--probe-root", str(root))
        assert proc.returncode == 0, f"serializer roundtrip must stay clean:\n{proc.stderr}"

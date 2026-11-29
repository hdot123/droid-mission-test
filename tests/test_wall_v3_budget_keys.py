"""Wall-v3 C1 键值语义统一契约（施工前清理 F1 落地批）。

三值一致锁：validator job 墙三处同值 ——
  1. 契约侧：seat-gates §2.4 [seat.validator.budgets] job_timeout_min（＝平台 envelope）
  2. 执法侧：lint_workflow_budgets 锁的 GITHUB_VALIDATE_JOB_TIMEOUT_MIN（team.yml 真值）
  3. 工作流侧：team.yml validate job timeout-minutes 真值
并另立键名消除同名异义：job_timeout_min（envelope 基座）≠ job_wall_min（单源
default_budgets 契约切片，validator=12，归 foreman_run_lib 单源与既有 lint 锁）。

序约束（DS4-01 处置建议③，执行序形态）：哨兵线覆盖会话墙
  soft_timeout_sec >= droid_wall_sec
且总包络收口
  soft_timeout_sec + adopt_reserve_sec <= job_timeout_min * 60。
核清留痕（seat-gates §2.4 budgets 注）：validator 现状 500 < 480+120 的表面冲突
不成立——adopt 储备是会话步之后的独立 adopt 步（run_adopt_step.py，GNU timeout
单独封顶），位于哨兵线之后，不占会话步预算；故契约锁「soft >= droid_wall」
而非「soft >= droid + adopt」加总形态。

「首个分析单元」机器值（DS4-03 处置建议）：first_persist_sec 键入承载席
（validator/worker）budgets 样例——首步落盘窗口＝会话开始后至首个 recorder
落盘事件的秒数上界。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "team"))

from budget_resolve import GITHUB_VALIDATE_JOB_TIMEOUT_MIN  # noqa: E402
from foreman_run_lib import default_budgets  # noqa: E402

SEAT_GATES = ROOT / "docs/wall-v3/seat-gates.md"
TEAM_YML = ROOT / ".github/workflows/team.yml"

# 契约侧三值（与 seat-gates §2.4 budgets 样例同批改锁）
CONTRACT_VALIDATOR_JOB_TIMEOUT_MIN = 15
CONTRACT_VALIDATOR_DROID_WALL_SEC = 480
CONTRACT_VALIDATOR_ADOPT_RESERVE_SEC = 120
CONTRACT_VALIDATOR_SOFT_TIMEOUT_SEC = 500

# single-source contractual slice stays 12 (foreman_run_lib default_budgets)
SINGLE_SOURCE_VALIDATOR_JOB_WALL_MIN = 12

# 「首个分析单元」机器值（C4；入承载席 budgets 键样例）
FIRST_PERSIST_SEC = 60


def _seat_gates_text() -> str:
    return SEAT_GATES.read_text(encoding="utf-8")


def _validator_budgets_fence() -> str:
    text = _seat_gates_text()
    m = re.search(r"\[seat\.validator\.budgets\](.*?)(?=```|\[seat\.validator\.verification\])", text, re.S)
    assert m, "[seat.validator.budgets] fence missing in seat-gates.md"
    return m.group(1)


class TestKeySplit:
    """键名迁移：envelope 基座另立 job_timeout_min，job_wall_min 归还单源切片。"""

    def test_validator_budgets_declares_job_timeout_min(self):
        fence = _validator_budgets_fence()
        m = re.search(r"^job_timeout_min\s*=\s*(\d+)\s*$", fence, re.M)
        assert m, "validator budgets fence must declare job_timeout_min"
        assert int(m.group(1)) == CONTRACT_VALIDATOR_JOB_TIMEOUT_MIN

    def test_validator_budgets_carries_no_job_wall_min(self):
        fence = _validator_budgets_fence()
        assert not re.search(r"^job_wall_min\s*=", fence, re.M), (
            "job_wall_min must not carry the envelope value in the budgets "
            "sample (C1: the key belongs to the single-source slice, 12)"
        )

    def test_single_source_slice_stays_12(self):
        assert default_budgets()["roles"]["validator"]["job_wall_min"] == (
            SINGLE_SOURCE_VALIDATOR_JOB_WALL_MIN
        )

    def test_envelope_base_comment_declares_distinction(self):
        fence = _validator_budgets_fence()
        assert "job_timeout_min" in fence
        assert "envelope" in fence, (
            "budgets comment must state the envelope/slice distinction (C1)"
        )

    def test_all_seat_gates_budgets_fences_use_new_key(self):
        """Every seat budgets sample in seat-gates uses job_timeout_min; the
        only legal job_wall_min references in wall-v3 docs are the single-source
        slice mentions (value 12) — never as the soft-timeout base."""
        text = _seat_gates_text()
        assert "job_wall_min*60" not in text, (
            "soft_timeout_formula must derive from job_timeout_min, not job_wall_min"
        )
        for fence_key in re.findall(r"^\s*job_wall_min\s*=", text, re.M):
            pytest.fail(f"seat-gates budgets fence still carries job_wall_min: {fence_key!r}")


class TestThreeWayAgreement:
    """三值一致：契约侧 job 墙键值 ↔ lint 锁值 ↔ team.yml timeout-minutes。"""

    def test_contract_side_matches_lint_lock(self):
        assert CONTRACT_VALIDATOR_JOB_TIMEOUT_MIN == GITHUB_VALIDATE_JOB_TIMEOUT_MIN

    def test_team_yml_validate_job_timeout_matches_lock(self):
        text = TEAM_YML.read_text(encoding="utf-8")
        m = re.search(
            r"name:\s*validator \(squad-leader style, evidence only\)([\s\S]*?)(?:\n  [a-z]|\Z)",
            text,
        )
        assert m, "validate job chunk not found in team.yml"
        chunk = m.group(1)
        mt = re.search(r"timeout-minutes:\s*(\d+)", chunk)
        assert mt, "validate job carries no timeout-minutes"
        assert int(mt.group(1)) == GITHUB_VALIDATE_JOB_TIMEOUT_MIN

    def test_three_values_agree(self):
        text = TEAM_YML.read_text(encoding="utf-8")
        m = re.search(
            r"name:\s*validator \(squad-leader style, evidence only\)([\s\S]*?)(?:\n  [a-z]|\Z)",
            text,
        )
        team_val = int(re.search(r"timeout-minutes:\s*(\d+)", m.group(1)).group(1))
        assert (
            CONTRACT_VALIDATOR_JOB_TIMEOUT_MIN
            == GITHUB_VALIDATE_JOB_TIMEOUT_MIN
            == team_val
        ), "contract-side / lint-lock / team.yml job wall diverged"


class TestOrderingInvariant:
    """序约束（执行序形态＋总包络）：soft >= droid_wall；soft + adopt <= job 秒。"""

    def _invariants(self) -> list[tuple[str, bool]]:
        soft = CONTRACT_VALIDATOR_SOFT_TIMEOUT_SEC
        droid = CONTRACT_VALIDATOR_DROID_WALL_SEC
        adopt = CONTRACT_VALIDATOR_ADOPT_RESERVE_SEC
        job_sec = CONTRACT_VALIDATOR_JOB_TIMEOUT_MIN * 60
        return [
            ("soft_timeout_sec >= droid_wall_sec", soft >= droid),
            ("soft_timeout_sec + adopt_reserve_sec <= job_timeout_min*60", soft + adopt <= job_sec),
        ]

    def test_validator_ordering_invariants_hold(self):
        failed = [name for name, ok in self._invariants() if not ok]
        assert not failed, f"ordering invariants violated: {failed}"

    def test_documented_numbers_match_contract_constants(self):
        fence = _validator_budgets_fence()
        for key, expected in (
            ("droid_wall_sec", CONTRACT_VALIDATOR_DROID_WALL_SEC),
            ("adopt_reserve_sec", CONTRACT_VALIDATOR_ADOPT_RESERVE_SEC),
            ("soft_timeout_sec", CONTRACT_VALIDATOR_SOFT_TIMEOUT_SEC),
        ):
            m = re.search(rf"^{key}\s*=\s*(\d+)\s*$", fence, re.M)
            assert m, f"validator budgets fence missing {key}"
            assert int(m.group(1)) == expected, f"{key} drifted vs contract constant"

    def test_single_source_budgets_satisfy_total_envelope(self):
        """The default_budgets slice (validator 480+120, wall 12m) must also
        satisfy the total envelope against the platform job (15m) — the lint's
        assert_validator_job_budget already enforces this; here we pin the
        arithmetic so the two faces cannot drift apart silently."""
        v = default_budgets()["roles"]["validator"]
        assert v["droid_wall_sec"] + v["adopt_reserve_sec"] <= GITHUB_VALIDATE_JOB_TIMEOUT_MIN * 60


class TestFirstPersistMachineValue:
    """C4：首步落盘窗口是机器值 first_persist_sec，不再是散文「首个分析单元」。"""

    def test_first_persist_sec_declared_for_carrier_seats(self):
        text = _seat_gates_text()
        for seat in ("validator", "worker"):
            m = re.search(
                rf"\[seat\.{seat}\.budgets\](.*?)(?=```|\[seat\.{seat}\.verification\])",
                text,
                re.S,
            )
            assert m, f"[seat.{seat}.budgets] fence missing"
            kv = re.search(r"^first_persist_sec\s*=\s*(\d+)\s*$", m.group(1), re.M)
            assert kv, f"[seat.{seat}.budgets] must declare first_persist_sec"
            assert int(kv.group(1)) == FIRST_PERSIST_SEC

    def test_no_prose_first_analysis_unit_in_wall_v3(self):
        for doc in sorted((ROOT / "docs/wall-v3").glob("*.md")) + [
            ROOT / "docs/领班制-面墙API设计稿-v3.md"
        ]:
            text = doc.read_text(encoding="utf-8")
            assert "首个分析单元" not in text, (
                f"{doc.name} still uses prose '首个分析单元'; window must be the "
                "machine value first_persist_sec (C4)"
            )

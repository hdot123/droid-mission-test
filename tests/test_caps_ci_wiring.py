"""面墙骨架 CI 接线契约测试（骨架批 F6 · VAL-CI-001）。

锁定 caps-gate 守卫与骨架测试面在 foreman-wall-ci.yml 的恒跑接线语义
（形制照引擎 test_module_wall_ci_wiring.py · VAL-GATE-001/002）：

- 守卫位恰一步全树模式 caps-gate 调用（push 腿与 PR 腿同一执行面，全树
  模式不依赖事件语境）；该步零条件门（step 级 if 缺席）、零
  continue-on-error——红即红，无 skip 软出口；
- 聚合门禁（ci-ok）needs 收口守卫位且判定只认 success（skip ≠ 放行，
  照引擎 ci-ok 逐项判定形制）；
- 触发面覆盖 push(main) 与 PR 双腿（opened/synchronize/reopened 至少在册）；
- 接线面与守卫本体/登记面互相锁定：脚本或 caps TOML 缺席即红，防悬空接线；
- 延迟出数链（VAL-MDIE-002 CI 面）：pytest 步 env 显式 WALL_V3_LATENCY_WRITE=1
  （payload 落登记路径，无 -s 形态）＋ upload-artifact 步上传该已知路径；
  两环均恒跑、零条件门、零 continue-on-error，卸步/卸旗标变异必红（R2-B2）；
- 声明通道（wall-registry-change）语义有守卫判词执法：改登记面的变更集
  无声明行 → wall-registry-change-undeclared 判词红（负例走 --probe-root
  tmp 探针树＋--changes，零真树污染）。

解析面说明：仓库零 pyyaml 依赖（requirements-dev 只有 pytest+jsonschema），
接线锁用与 lint 族同款的文本切片读取（job/step 块定界），不引新依赖。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_YML = REPO_ROOT / ".github" / "workflows" / "foreman-wall-ci.yml"
GUARDS_JOB = "foreman-wall-contract"
CI_OK_JOB = "ci-ok"
CAPS_GUARD_SCRIPT = "scripts/team/check_seat_caps.py"
# 全树模式调用形态（恒跑步——push 腿与 PR 腿同一执行面，不依赖事件语境）。
CAPS_GUARD_INVOCATION = f"python3 {CAPS_GUARD_SCRIPT}"
# 骨架测试面（F2-F6 产物＋F1 三值一致契约＋R5 锚回归锁；增删测试文件必须同批改这里与 workflow）。
SKELETON_TEST_FILES = (
    "tests/test_seat_caps_contract.py",
    "tests/test_wall_v3_budget_keys.py",
    "tests/test_worker_wrapper.py",
    "tests/test_session_supervisor.py",
    "tests/test_wall_v3_must_die.py",
    "tests/test_caps_ci_wiring.py",
    "tests/test_team_yml_anchor_lock.py",
)
# 变更集声明标记（与守卫 WALL_REGISTRY_CHANGE_DECLARATION 同字面；
# 变更集判词只认「# wall-registry-change: true」注释行形态）。
DECLARATION_MARKER = "wall-registry-change: true"
# PR 腿 changeset 守卫步的门形态（照引擎 PR-only 步同款——本步的门就是
# 事件语境本身，push 腿无 changeset 可言）。
PR_ONLY_GATE = "github.event_name == 'pull_request'"
# 延迟出数链（wall-v3 VAL-MDIE-002 CI 面）：旗标名／登记路径／artifact 步。
# 旗标语义登记面＝tests/test_wall_v3_must_die.py（WALL_V3_LATENCY_WRITE=1
# 时 payload 落 LATENCY_FIXTURE 已知路径，无 -s 形态）；本锁只锁 CI 侧两环
# 接线（env 旗标＋upload-artifact），变异负对照见
# TestWiringLockMutationControls。
LATENCY_FLAG = "WALL_V3_LATENCY_WRITE"
LATENCY_FLAG_VALUE = "1"
LATENCY_PAYLOAD_PATH = "tests/fixtures/wall-v3/latency.json"
LATENCY_ARTIFACT_STEP_NAME = "Upload enforcement latency profile (wall-v3, always-on)"


def _unquote(value: str) -> str:
    """剥 YAML 标量引号（``"1"``/``'1'`` → ``1``）；非成对引号原样返回。"""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _ci_text() -> str:
    return CI_YML.read_text(encoding="utf-8")


def _job_block(text: str, job: str) -> str:
    """两空格 job 块切片（照 lint_workflow_needs 的 scoped 结构读取形制）。"""
    m = re.search(rf"^  {re.escape(job)}:\n(.*?)(?=^  [A-Za-z_-]+:\n|\Z)", text, re.S | re.M)
    assert m, f"job block missing: {job}"
    return m.group(1)


def _steps(job: str) -> list[dict[str, str]]:
    """step 级切片：``- name:``/``- uses:`` 定界，保 name/run/if/uses 及
    continue-on-error 顶层字段；块式 ``if:``（值在后续行）同样捕获。

    盲区收口（scrutiny round-1）：只保四键会让 step 级 continue-on-error
    断言结构上不可达（键永远不在 dict 里），块式 if 也漏检——本读取面
    必须让「掩蔽键在不在」本身可断言。run 块体（10+ 空格）不误入键集。
    R2-B2 收口：块式 ``env:``/``with:`` 的续行映射键以 ``env.<NAME>``/
    ``with.<key>`` 形态入 dict（标量引号剥除）——延迟旗标与 artifact
    路径/失败形态必须在键面可见（「旗标在不在」本身可断言），剥旗标
    变异才可判红。列表项融合键（``- name: X``，键与定界符同行）同样
    8 列等效入面——此前 step 名结构性不可见，artifact 步点名锁不可达。
    """
    body = _job_block(_ci_text(), job)
    m = re.search(r"^    steps:\n(.*?)(?=^\S|\Z)", body, re.S | re.M)
    assert m, f"job {job} must declare steps"
    steps_text = m.group(1)
    chunks = re.split(r"(?=^      - )", steps_text, flags=re.M)
    out: list[dict[str, str]] = []
    for chunk in chunks:
        chunk = chunk.rstrip()
        if not chunk.startswith("      - "):
            continue
        step: dict[str, str] = {}
        lines = chunk.splitlines()
        for i, line in enumerate(lines):
            # 列表项融合键（``- name: X``／``- uses: X``）归一为 8 列独立
            # 键形后再走同一匹配面——10+ 空格块体仍不进键匹配。
            fused = re.match(r"^      - ([A-Za-z-]+): (.*)$", line)
            if fused:
                line = f"        {fused.group(1)}: {fused.group(2)}"
            # 块式标量续行（10+ 空格，如 if: >- 的折行体）不进键匹配。
            if re.match(r"^          \S", line):
                continue
            step_match = re.match(r"^        ([A-Za-z-]+): (.*)$", line)
            if step_match:
                key = step_match.group(1)
                value = _unquote(step_match.group(2).strip())
                if key in ("name", "run", "if", "uses", "continue-on-error") and key not in step:
                    if value in (">-", ">", "|", "|-") :
                        # 折叠/字面指示符＝值在续行——块式 run 体（``run: |``）
                        # 全体续行按行拼接（换行归空格），旗标/掩蔽面在多行
                        # run 体任何一行都可见（PR changeset 步的 run 是
                        # 多行 shell 块——单行捕获会让 --pr-diff 调用面
                        # 结构性不可见，round-5 收口）。
                        body: list[str] = []
                        for nxt in lines[i + 1 :]:
                            if nxt.startswith("          "):
                                body.append(nxt.strip())
                            elif nxt.strip():
                                break
                        step[key] = " ".join(body) if body else value
                    else:
                        step[key] = value
                continue
            # 块式形态：``key:`` 后值换行缩进（如块式 if:）——键必须可见，
            # 首个续行值随行捕获（>-/|/裸值），掩蔽面不靠值完整语义判定。
            block_match = re.match(r"^        ([A-Za-z-]+):\s*$", line)
            if block_match:
                key = block_match.group(1)
                if key in ("if", "continue-on-error") and key not in step:
                    nxt = lines[i + 1] if i + 1 < len(lines) else ""
                    step[key] = (
                        nxt.strip() if nxt.startswith("          ") and nxt.strip() else "<block>"
                    )
                if key in ("env", "with"):
                    # 块式映射：续行（10+ 空格）的 NAME: value 以
                    # env.<NAME>/with.<key> 形态逐条入 dict（映射面可见）。
                    j = i + 1
                    while j < len(lines):
                        entry = re.match(r"^          ([A-Za-z_][A-Za-z0-9_-]*): (.*)$", lines[j])
                        if not entry:
                            break
                        step[f"{key}.{entry.group(1)}"] = _unquote(entry.group(2).strip())
                        j += 1
        out.append(step)
    return out


def _caps_guard_steps() -> list[dict[str, str]]:
    return [s for s in _steps(GUARDS_JOB) if CAPS_GUARD_SCRIPT in str(s.get("run") or "")]


def _caps_changeset_steps() -> list[dict[str, str]]:
    return [
        s for s in _caps_guard_steps()
        if "--pr-diff" in str(s.get("run") or "")
    ]


def _caps_full_tree_steps() -> list[dict[str, str]]:
    return [
        s for s in _caps_guard_steps()
        if "--pr-diff" not in str(s.get("run") or "") and "--changes" not in str(s.get("run") or "")
    ]


def _pytest_step(steps: list[dict[str, str]]) -> dict[str, str]:
    for step in steps:
        run = str(step.get("run") or "")
        if "pytest " in run and " -q" in run:
            return step
    raise AssertionError("pytest step missing from guards job")


def _artifact_steps(steps: list[dict[str, str]]) -> list[dict[str, str]]:
    return [s for s in steps if str(s.get("uses") or "").startswith("actions/upload-artifact@")]


def test_caps_guard_step_wired_exactly_once_and_full_tree() -> None:
    """push 腿兜底：守卫位内恰一步全树模式 caps-gate 调用。

    全树步零模式旗标（--probe-root/--changes/--pr-diff 全缺席）；声明判词
    不在全树执法（VAL-CI-001 round-2 语义修正），PR 变更集由 changeset 步
    承接（test_caps_changeset_step_wired_pr_only）。
    """
    matches = _caps_full_tree_steps()
    assert len(matches) == 1, f"全树模式 caps-gate 调用应恰有 1 处（found {len(matches)}）"
    run = " ".join(str(matches[0]["run"]).split())
    assert run == CAPS_GUARD_INVOCATION, f"调用形态漂移：{run!r}"
    for mode_flag in ("--probe-root", "--changes", "--pr-diff"):
        assert mode_flag not in run, f"全树兜底步不得携带模式旗标 {mode_flag}"


def test_caps_changeset_step_wired_pr_only() -> None:
    """PR 腿恰一步变更集守卫（VAL-CI-001 round-2 收口，形制照引擎 U-3）。

    锁定四处语义：
    - 恰一步调用 --pr-diff（与全树步分工：full-tree 恰 1＋pr-diff 恰 1）；
    - step 级 PR-only 条件门（push 腿无 changeset，事件语境缺失即空 diff 面；
      skip 软出口豁免——本步的门就是事件语境本身）；
    - PR diff base...HEAD 落盘 RUNNER_TEMP 后喂守卫（base ref 不可解析回退
      事件 base sha，三点 merge-base 语义不变）；
    - 声明双通道接线（round-3 收口）：PR body 先取值后以 --changes-text
      "$PR_BODY" 喂守卫全局通道（raw 行前置废止——守卫只读 + 行，前置行
      到不了判词）；零 continue-on-error。
    """
    matches = _caps_changeset_steps()
    assert len(matches) == 1, f"变更集守卫调用应恰有 1 处（found {len(matches)}）"
    step = matches[0]
    run = " ".join(str(step.get("run") or "").split())
    step_if = " ".join(str(step.get("if") or "").split())
    assert step_if == PR_ONLY_GATE, f"changeset 守卫步必须 PR-only：{step_if!r}"
    assert not step.get("continue-on-error"), "changeset 守卫步不得 continue-on-error"
    assert "--pr-diff" in run, "变更集守卫必须走 --pr-diff（PR diff 新增行真源）"
    assert 'git diff "origin/${{ github.base_ref }}...HEAD"' in run, f"三点 merge-base diff 漂移：{run!r}"
    assert "git diff" in run and "...HEAD" in run, "必须 base...HEAD 形态"
    assert "RUNNER_TEMP" in run, "diff 必须落盘 RUNNER_TEMP（多行载荷不过 argv）"
    assert "gh pr view" in run, "声明通道缺席：PR body 取值必须在场"
    assert "--jq '.body'" in run, "PR body 必须先取值再传递（pipefail SIGPIPE 面）"
    # round-3：body 通道改走 --changes-text（全局声明通道），raw 行前置废止。
    assert '--changes-text "$PR_BODY"' in run, (
        "PR body 必须经 --changes-text 喂守卫全局通道（raw 行前置到不了判词）"
    )
    assert "cat -" not in run or "--changes-text" in run, "raw 前置形态不得回归"
    assert not re.search(r"printf\s+'# wall-registry-change: true\\n'\s*\|\s*cat", run), (
        "raw 声明行前置废止（守卫只读 + 行，前置行永远到不了判词）"
    )
    assert not re.search(r"gh pr view.*\|\s*grep", run), "声明检测不得走管道 grep"


def test_caps_guard_step_unconditional() -> None:
    """守卫步零 continue-on-error、零掩蔽退出码（全树兜底步＋PR 变更集步同面）。

    变更集步的 PR-only if 是其事件语境门本身，不在掩蔽面内（engine U-3
    同款豁免）；除此之外两守卫步零 step 级 if——红即红，无 skip 软出口。
    """
    full_tree = _caps_full_tree_steps()
    assert len(full_tree) == 1
    step = full_tree[0]
    assert "if" not in step, "全树兜底步不得携带 step 级条件门（skip 软出口）"
    assert not step.get("continue-on-error"), "全树兜底步不得 continue-on-error"
    run = str(step.get("run") or "")
    assert not re.search(r"\|\|\s*true\b", run), "守卫步不得掩蔽退出码（|| true 软出口）"
    cs = _caps_changeset_steps()
    assert len(cs) == 1
    assert not cs[0].get("continue-on-error"), "changeset 守卫步不得 continue-on-error"
    assert not re.search(r"\|\|\s*true\b", str(cs[0].get("run") or "")), (
        "changeset 守卫步不得掩蔽退出码（|| true 软出口）"
    )


def test_job_free_of_error_masking() -> None:
    """守卫位整体（job 级＋全部 steps）无 continue-on-error 掩蔽面。"""
    body = _job_block(_ci_text(), GUARDS_JOB)
    assert not re.search(r"^    continue-on-error:", body, re.M), "守卫位 job 级不得 continue-on-error"
    for step in _steps(GUARDS_JOB):
        assert "continue-on-error" not in step, (
            f"守卫位 step「{step.get('name')}」不得 continue-on-error"
        )


def test_guards_job_carries_two_leg_gate() -> None:
    """守卫位 job 级门＝两腿同面语义（push 恒跑 ∨ same-source PR）。"""
    body = _job_block(_ci_text(), GUARDS_JOB)
    m = re.search(r"^    if:\s*(.+)$", body, re.M)
    assert m, "守卫位 job 必须声明两腿门"
    gate = " ".join(m.group(1).split())
    assert gate == (
        "github.event_name == 'push' || "
        "github.event.pull_request.head.repo.full_name == github.repository"
    ), f"两腿门漂移：{gate!r}"


def test_workflow_triggers_cover_both_legs() -> None:
    """触发面覆盖 push(main) 与 PR 双腿（opened/synchronize/reopened 至少在册）。"""
    text = _ci_text()
    push = re.search(r"^on:\n  push:\n    branches: (.*?)\n  pull_request:", text, re.S | re.M)
    assert push, "push 腿触发面缺席"
    assert re.search(r"\bmain\b", push.group(1)), "push 腿必须覆盖 main"
    pr = re.search(r"^  pull_request:\n    branches: (.*?)(?=^jobs:)", text, re.S | re.M)
    assert pr, "PR 腿触发面缺席"
    assert re.search(r"\bmain\b", pr.group(1)), "PR 腿必须覆盖 main"
    for required in ("opened", "synchronize", "reopened"):
        assert f"- {required}" in pr.group(1), f"PR 触发类型缺 {required}"


def test_ci_ok_collects_guards_success_only() -> None:
    """聚合门禁 needs 收口守卫位，且判定只认 success（skip ≠ 放行）。"""
    ok_body = _job_block(_ci_text(), CI_OK_JOB)
    needs = re.search(r"^    needs:\n((?:      - .+\n)+)", ok_body, re.M)
    assert needs and GUARDS_JOB in needs.group(1), "聚合门禁未收口守卫位"
    m = re.search(
        rf'\[\[ "\$\{{{{ needs\.{GUARDS_JOB}\.result }}}}" == "success" \]\]\s*\|\|\s*\{{ echo "FAIL: {GUARDS_JOB}"; FAILED=1; \}}',
        ok_body,
    )
    assert m, "聚合门禁对守卫位的 success-only 判定漂移"
    assert re.search(r"^    if: always\(\)", ok_body, re.M), "聚合门禁必须恒跑（if: always）"


def test_skeleton_test_face_wired() -> None:
    """骨架测试面（seat_caps 契约＋组件面＋必死样本＋接线锁）恒跑在册。

    pytest 步的 run 块逐文件点名（非 glob）——增删测试文件必须同批改本锁。
    """
    for step in _steps(GUARDS_JOB):
        run = str(step.get("run") or "")
        if "pytest " in run and " -q" in run:
            for name in SKELETON_TEST_FILES:
                assert name in run, f"{name} exists but is not run by CI"
            return
    raise AssertionError("pytest step missing from guards job")


def test_wiring_targets_exist() -> None:
    """接线不悬空：守卫本体、登记正本与骨架测试文件在树（absent 即红）。"""
    assert (REPO_ROOT / CAPS_GUARD_SCRIPT).is_file(), "caps-gate 守卫本体缺席"
    assert (REPO_ROOT / "docs/specs/foreman-caps.v1.toml").is_file(), "登记正本缺席"
    for rel in SKELETON_TEST_FILES:
        assert (REPO_ROOT / rel).is_file(), f"骨架测试面缺席：{rel}"


class TestWiringLockMutationControls:
    """接线锁变异负对照（tmp 副本上解析，零真树污染）。

    锁强度自证：_steps() 读取面必须能看见 step 级 continue-on-error（含
    块式 if:）——掩蔽键注入守卫步后 caps-guard 切片必须非空即判红面。
    R2-B2 出数链锁强度自证：卸 env 旗标／删 artifact 步／降 if-no-files-
    found 形态的变异副本上，对应接线锁必须 AssertionError（变异必红）。
    """

    @staticmethod
    def _text_without_latency_flag() -> str:
        return _ci_text().replace(
            "        env:\n          WALL_V3_LATENCY_WRITE: \"1\"\n",
            "",
        )

    @staticmethod
    def _text_without_artifact_step() -> str:
        return _ci_text().replace(
            "      # wall-v3 延迟出数链第二环：上传上一步落盘的延迟 payload（恒跑、\n"
            "      # 无条件门、payload 缺席即红——零静默绿）。\n"
            "      - name: Upload enforcement latency profile (wall-v3, always-on)\n"
            "        uses: actions/upload-artifact@v4\n"
            "        with:\n"
            "          name: wall-v3-enforcement-latency\n"
            "          path: tests/fixtures/wall-v3/latency.json\n"
            "          if-no-files-found: error\n",
            "",
        )

    @staticmethod
    def _text_with_if_no_files_found_silenced() -> str:
        return _ci_text().replace(
            "          if-no-files-found: error",
            "          if-no-files-found: warn",
        )

    @staticmethod
    def _text_with_step_if_injected(step_name: str, if_body: str) -> str:
        """step 级 if 注入：在指定 name 的 step 行后插 if 行（name→run 之间
        有注释/env 块的 step 同样命中——注入点锚定 name 行）。"""
        text = _ci_text()
        m = re.search(rf"^      - name: {re.escape(step_name)}\n", text, re.M)
        assert m, f"target step not found in the real workflow: {step_name}"
        return text[:m.end()] + f"        if: {if_body}\n" + text[m.end():]

    @staticmethod
    def _text_with_upload_before_pytest() -> str:
        """artifact 步（含其前导注释块）移到 pytest 步之前（步序翻转）。"""
        text = _ci_text()
        pytest_step = re.search(
            r"^      - name: Schema \+ contract pytest \(foreman wall \+ wall-v3 skeleton face\)\n"
            r"(?:        env:\n          WALL_V3_LATENCY_WRITE: \"1\"\n)?"
            r"(?:(?!^      - )\S.*\n(?!.{9}- ))*",
            text, re.M,
        )
        artifact_step = re.search(
            r"^      # wall-v3 延迟出数链第二环：上传上一步落盘的延迟 payload（恒跑、\n"
            r"      # 无条件门、payload 缺席即红——零静默绿）。\n"
            r"      - name: Upload enforcement latency profile \(wall-v3, always-on\)\n"
            r"        uses: actions/upload-artifact@v4\n"
            r"        with:\n"
            r"          name: wall-v3-enforcement-latency\n"
            r"          path: tests/fixtures/wall-v3/latency.json\n"
            r"          if-no-files-found: error\n",
            text, re.M,
        )
        assert pytest_step and artifact_step, "pytest/artifact step shapes not found"
        assert artifact_step.start() > pytest_step.start(), "real order must be pytest then artifact"
        # 先摘下 artifact 块，再插回 pytest 步（含前导注释行）之前。
        without_artifact = text[:artifact_step.start()] + text[artifact_step.end():]
        pytest_in_new = re.search(
            r"^      - name: Schema \+ contract pytest \(foreman wall \+ wall-v3 skeleton face\)\n",
            without_artifact, re.M,
        )
        assert pytest_in_new, "pytest step lost during reorder"
        return (
            without_artifact[:pytest_in_new.start()]
            + artifact_step.group(0)
            + without_artifact[pytest_in_new.start():]
        )

    @staticmethod
    def _text_with_pr_paths_ignore() -> str:
        """pull_request 触发器 paths-ignore 注入（PR 腿对骨架面变更静默 skip）。"""
        text = _ci_text()
        anchor = re.search(r"^  pull_request:\n    branches: \[[^\]]*\]\n", text, re.M)
        assert anchor, "pull_request trigger block not found"
        return text[:anchor.end()] + "    paths-ignore:\n      - '**'\n" + text[anchor.end():]

    @staticmethod
    def _text_without_changeset_step() -> str:
        """删 PR 腿 changeset 守卫步变异（含前导注释块）——接线退化负对照。"""
        text = _ci_text()
        m = re.search(
            r"^      # Caps-gate PR 变更集守卫（VAL-CI-001 round-2 收口，PR only）：PR diff\n"
            r"(?:^      # .*\n)*?"
            r"^      - name: Caps-gate changeset guard \(PR only\)\n"
            r"(?:(?!^      - )(?!^jobs:).)*\n?",
            text, re.M | re.S,
        )
        assert m, "changeset step block not found in the real workflow"
        return text[:m.start()] + text[m.end():]

    @staticmethod
    def _text_changeset_step_without_pr_gate() -> str:
        """changeset 步剥 PR-only 条件门变异（门形态漂移负对照）。"""
        text = _ci_text()
        old = (
            "      - name: Caps-gate changeset guard (PR only)\n"
            "        if: github.event_name == 'pull_request'\n"
            "        env:\n"
        )
        assert old in text, "changeset step gate shape not found"
        return text.replace(old, "      - name: Caps-gate changeset guard (PR only)\n        env:\n")

    @staticmethod
    def _ci_text_changeset_step_downgraded() -> str:
        """PR 腿 changeset 步的守卫调用退化为全树模式（--pr-diff 摘除）。"""
        text = _ci_text()
        needle = (
            "python3 scripts/team/check_seat_caps.py --pr-diff \"$CHANGES_DIFF\" "
            "--changes-text \"$PR_BODY\""
        )
        assert needle in text, "pr-diff invocation not found in the real workflow"
        return text.replace(needle, "python3 scripts/team/check_seat_caps.py")

    PYTEST_STEP_NAME = "Schema + contract pytest (foreman wall + wall-v3 skeleton face)"
    BUDGETS_LINT_STEP_NAME = "Workflow budget lint (batch-3)"

    def _steps_on_text(self, text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
        probe = tmp_path / "foreman-wall-ci.yml"
        probe.write_text(text, encoding="utf-8")
        # 裸 pytest（CI 形态）下 repo 根不在 sys.path——import tests.* 会
        # ModuleNotFoundError（R2-B1）；取当前已加载模块对象同效且免 seed。
        mod = sys.modules[__name__]

        monkeypatch.setattr(mod, "CI_YML", probe, raising=False)
        return mod._steps(GUARDS_JOB)

    def test_steps_reader_sees_step_level_continue_on_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """continue-on-error: true 注入守卫步 → _steps() 必须看见该键（可判红）。"""
        text = _ci_text().replace(
            f"      - name: Caps-gate seat-caps guard (full tree, always-on)\n        run: {CAPS_GUARD_INVOCATION}",
            f"      - name: Caps-gate seat-caps guard (full tree, always-on)\n"
            f"        continue-on-error: true\n        run: {CAPS_GUARD_INVOCATION}",
        )
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        guard = [
            s for s in steps
            if CAPS_GUARD_SCRIPT in str(s.get("run") or "")
            and "--pr-diff" not in str(s.get("run") or "")
        ]
        assert len(guard) == 1
        assert guard[0].get("continue-on-error") == "true", (
            "wiring-lock reader must surface step-level continue-on-error "
            "(previously structurally unreachable)"
        )

    def test_steps_reader_sees_block_form_if(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """块式 ``if:``（值在后续行）注入守卫步 → _steps() 必须看见 if 键。"""
        text = _ci_text().replace(
            f"      - name: Caps-gate seat-caps guard (full tree, always-on)\n        run: {CAPS_GUARD_INVOCATION}",
            f"      - name: Caps-gate seat-caps guard (full tree, always-on)\n"
            f"        if: >-\n          github.event_name == 'push'\n"
            f"        run: {CAPS_GUARD_INVOCATION}",
        )
        assert text != _ci_text()
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        guard = [
            s for s in steps
            if CAPS_GUARD_SCRIPT in str(s.get("run") or "")
            and "--pr-diff" not in str(s.get("run") or "")
        ]
        assert len(guard) == 1
        assert "if" in guard[0], "block-form step-level if must be visible to the lock"
        assert "push" in str(guard[0].get("if")), "block-form if body must be captured"

    def test_latency_flag_stripped_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """卸 env 旗标变异 → 出数链第一环锁必红（变异必红）。"""
        text = self._text_without_latency_flag()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="WALL_V3_LATENCY_WRITE"):
            TestLatencyObservabilityWiring().test_pytest_step_exports_latency_write_flag()

    def test_artifact_step_removed_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """删 upload-artifact 步变异 → 出数链第二环锁必红（变异必红）。"""
        text = self._text_without_artifact_step()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError):
            TestLatencyObservabilityWiring().test_artifact_step_uploads_latency_payload_unconditionally()

    def test_if_no_files_found_silenced_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """if-no-files-found 降级 warn 变异 → 缺席即红锁必红（零静默绿）。"""
        text = self._text_with_if_no_files_found_silenced()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="缺席必须红"):
            TestLatencyObservabilityWiring().test_artifact_step_uploads_latency_payload_unconditionally()

    def test_pytest_step_if_injected_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """pytest 步注入 step 级 if → 恒跑面断言必红（变异必红；VAL-CI-001）。"""
        text = self._text_with_step_if_injected(
            self.PYTEST_STEP_NAME, "github.event_name == 'push'",
        )
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="恒跑"):
            _assert_no_step_level_if(steps)

    def test_lint_step_if_injected_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """lint 步注入 step 级 if → 恒跑面断言必红（lint 是 CI 面交付门）。"""
        text = self._text_with_step_if_injected(
            self.BUDGETS_LINT_STEP_NAME, "github.event_name == 'push'",
        )
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="恒跑"):
            _assert_no_step_level_if(steps)

    def test_upload_before_pytest_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """artifact 步移到 pytest 步之前 → 步序锁必红（上传旧 payload＝出数链断裂）。"""
        text = self._text_with_upload_before_pytest()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="之后"):
            TestLatencyObservabilityWiring().test_artifact_step_uploads_latency_payload_unconditionally()
        with pytest.raises(AssertionError, match="之后"):
            TestWiringLockStructure().test_artifact_step_follows_pytest_step()

    def test_pr_paths_ignore_injected_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """pull_request 触发器注入 paths-ignore → 双腿触发面锁必红（PR 腿静默 skip）。"""
        text = self._text_with_pr_paths_ignore()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        probe = tmp_path / "foreman-wall-ci.yml"
        probe.write_text(text, encoding="utf-8")
        mod = sys.modules[__name__]
        monkeypatch.setattr(mod, "CI_YML", probe, raising=False)
        with pytest.raises(AssertionError, match="paths-ignore"):
            TestWiringLockStructure().test_pr_trigger_has_no_paths_ignore()

    def test_changeset_step_removed_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """删 PR 腿 changeset 守卫步 → PR 腿接线锁必红（VAL-CI-001 变异负对照）。"""
        text = self._text_without_changeset_step()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        with pytest.raises(AssertionError, match="恰有 1 处"):
            mod = sys.modules[__name__]
            with monkeypatch.context() as m:
                m.setattr(mod, "_steps", lambda job: steps, raising=False)
                mod.test_caps_changeset_step_wired_pr_only()

    def test_changeset_step_downgraded_to_full_tree_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """PR 腿 changeset 步退化为全树调用 → --pr-diff 接线锁必红（变异负对照）。"""
        text = self._ci_text_changeset_step_downgraded()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        assert not [s for s in steps if "--pr-diff" in str(s.get("run") or "")], (
            "mutation must actually strip the pr-diff invocation"
        )
        mod = sys.modules[__name__]
        with monkeypatch.context() as m:
            m.setattr(mod, "_steps", lambda job: steps, raising=False)
            with pytest.raises(AssertionError, match="恰有 1 处"):
                mod.test_caps_changeset_step_wired_pr_only()

    def test_changeset_step_gate_removed_must_be_red(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """changeset 步剥 PR-only 门 → 门形态锁必红（事件语境门漂移负对照）。"""
        text = self._text_changeset_step_without_pr_gate()
        assert text != _ci_text(), "mutation must apply to the real workflow shape"
        steps = self._steps_on_text(text, tmp_path, monkeypatch)
        mod = sys.modules[__name__]
        with monkeypatch.context() as m:
            m.setattr(mod, "_steps", lambda job: steps, raising=False)
            with pytest.raises(AssertionError, match="PR-only"):
                mod.test_caps_changeset_step_wired_pr_only()


def test_workflow_carries_registry_change_declaration() -> None:
    """CI 载体自身是登记面：文件内必须带声明行（变更集判词的恒跑语境同款）。"""
    assert f"# {DECLARATION_MARKER}" in _ci_text(), (
        f"CI 载体缺声明行（'# {DECLARATION_MARKER}'）"
    )


def _assert_no_step_level_if(steps: list[dict[str, str]]) -> None:
    """守卫位全部 steps 零 step 级 if（恒跑面——lock-strength 收口 R1）。"""
    for step in steps:
        assert "if" not in step, (
            f"守卫位 step「{step.get('name')}」不得携带 step 级条件门（恒跑面）"
        )


class TestWiringLockStructure:
    """守卫位结构与触发面锁（恒跑恰一步的 lock-strength 收口，R1 四负对照）。

    pytest 步/lint 步 step 级 if、artifact 步序（upload 必须在 pytest 之后）、
    pull_request 触发器 paths-ignore——四处变异各自必红（负对照在
    TestWiringLockMutationControls）。
    """

    def test_pytest_step_unconditional(self) -> None:
        """pytest 步（骨架测试面）零 step 级 if。"""
        _assert_no_step_level_if([_pytest_step(_steps(GUARDS_JOB))])

    def test_lint_steps_unconditional(self) -> None:
        """五 lint 步零 step 级 if（lint 是 CI 面交付门，恒跑）。"""
        lint_steps = [
            s for s in _steps(GUARDS_JOB)
            if "lint_workflow_" in str(s.get("run") or "")
            or "lint_gh_project_parse" in str(s.get("run") or "")
        ]
        assert len(lint_steps) == 5, f"五 lint 步应恰有 5 处（found {len(lint_steps)}）"
        _assert_no_step_level_if(lint_steps)

    def test_artifact_step_follows_pytest_step(self) -> None:
        """artifact 步必须在 pytest 步之后（上传的 payload 是本步落盘的实测数）。"""
        steps = _steps(GUARDS_JOB)
        pytest_idx = next(
            (i for i, s in enumerate(steps) if "pytest " in str(s.get("run") or "") and " -q" in str(s.get("run") or "")),
            None,
        )
        artifact_idx = next(
            (i for i, s in enumerate(steps) if str(s.get("uses") or "").startswith("actions/upload-artifact@")),
            None,
        )
        assert pytest_idx is not None and artifact_idx is not None, "pytest/artifact 步缺席"
        assert artifact_idx > pytest_idx, (
            f"upload-artifact 步（idx {artifact_idx}）必须在 pytest 步（idx {pytest_idx}）之后"
            "——先传后跑＝上传旧 payload（出数链断裂）"
        )

    def test_pr_trigger_has_no_paths_ignore(self) -> None:
        """pull_request 触发器零 paths/paths-ignore（PR 腿恒触发，静默 skip 面）。"""
        text = _ci_text()
        pr = re.search(r"^  pull_request:\n((?:(?!^  [A-Za-z_-]+:).)*?)(?=^jobs:)", text, re.S | re.M)
        assert pr, "pull_request trigger block missing"
        body = pr.group(1)
        assert not re.search(r"^    paths(-ignore)?:", body, re.M), (
            "pull_request 触发器不得带 paths/paths-ignore（骨架面恒在 PR 腿执行面内）"
        )


class TestLatencyObservabilityWiring:
    """延迟出数链接线（wall-v3 VAL-MDIE-002 CI 面，R2-B2）。

    选形制 a（artifact，读 workflow 现状后定）：pytest 步 env 显式
    WALL_V3_LATENCY_WRITE=1 → payload 落登记路径（无 -s 形态）；
    upload-artifact 步上传该已知路径，payload 缺席即红（if-no-files-found:
    error）。两环恒跑接线锁＋变异负对照见 TestWiringLockMutationControls。
    """

    def test_pytest_step_exports_latency_write_flag(self) -> None:
        """pytest 步必须 env 显式 WALL_V3_LATENCY_WRITE=1（出数链第一环）。"""
        step = _pytest_step(_steps(GUARDS_JOB))
        assert step.get(f"env.{LATENCY_FLAG}") == LATENCY_FLAG_VALUE, (
            "pytest step must export WALL_V3_LATENCY_WRITE=1 "
            "(latency payload onto the registered path; -s form not accepted)"
        )

    def test_artifact_step_uploads_latency_payload_unconditionally(self) -> None:
        """upload-artifact 步恒跑上传登记路径 payload，缺席即红（第二环）。"""
        steps = _steps(GUARDS_JOB)
        matches = _artifact_steps(steps)
        assert len(matches) == 1, f"upload-artifact 步应恰有 1 处（found {len(matches)}）"
        step = matches[0]
        assert step.get("name") == LATENCY_ARTIFACT_STEP_NAME, "artifact 步名漂移"
        assert step.get("with.path") == LATENCY_PAYLOAD_PATH, "上传路径必须＝登记 payload 路径"
        assert step.get("with.if-no-files-found") == "error", "payload 缺席必须红（零静默绿）"
        assert "if" not in step, "artifact 步不得携带 step 级条件门"
        assert not step.get("continue-on-error"), "artifact 步不得 continue-on-error"
        # 步序锁（R1 收口）：upload 必须在 pytest 步之后——先传后跑＝上传旧
        # payload，出数链断裂（负对照 test_upload_before_pytest_must_be_red）。
        pytest_idx = next(
            (i for i, s in enumerate(steps) if "pytest " in str(s.get("run") or "") and " -q" in str(s.get("run") or "")),
            None,
        )
        artifact_idx = steps.index(step)
        assert pytest_idx is not None and artifact_idx > pytest_idx, (
            f"upload-artifact 步（idx {artifact_idx}）必须在 pytest 步（idx {pytest_idx}）之后"
            "——先传后跑＝上传旧 payload（出数链断裂）"
        )

    def test_latency_fixture_path_is_wired_registration_face(self) -> None:
        """登记路径形态锁由必死样本族承载（同路径双面咬合，防各自漂移）。"""
        must_die = (REPO_ROOT / "tests" / "test_wall_v3_must_die.py").read_text(encoding="utf-8")
        assert LATENCY_PAYLOAD_PATH in must_die, "登记路径未在必死样本族登记面在案"
        assert LATENCY_FLAG in must_die, "旗标名未在必死样本族登记面在案"


# ---------------------------------------------------------------------------
# wall-registry-change 通道验证（tmp 探针树负例，零真树污染）
# ---------------------------------------------------------------------------


def _run_guard(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(REPO_ROOT / CAPS_GUARD_SCRIPT), *args],
        capture_output=True, text=True, timeout=120, cwd=str(REPO_ROOT),
    )


class TestWallRegistryChangeChannel:
    """改墙本体的变更集无声明行 → 守卫判词红（判词 wall-registry-change-undeclared）。

    负例载体＝tmp 探针树（无声明行的登记快照）＋--changes 变更集——三件
    登记面（caps TOML／守卫本体／CI 载体）逐一面过判词；正对照＝带声明
    变更集绿。真树 caps 自带声明行，负例必须隔离在探针根防误判已声明。
    """

    _FACE_SAMPLES = (
        ("M\tdocs/specs/foreman-caps.v1.toml\n", "caps TOML"),
        ("M\tscripts/team/check_seat_caps.py\n", "守卫本体"),
        ("M\t.github/workflows/foreman-wall-ci.yml\n", "CI 载体"),
    )

    @staticmethod
    def _probe_root(tmp_path: Path) -> Path:
        root = tmp_path / "probe"
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        caps_text = (REPO_ROOT / "docs/specs/foreman-caps.v1.toml").read_text(encoding="utf-8")
        (root / "docs/specs/foreman-caps.v1.toml").write_text(
            "\n".join(
                line for line in caps_text.splitlines() if DECLARATION_MARKER not in line
            ),
            encoding="utf-8",
        )
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return root

    @pytest.mark.parametrize("changes,face", list(_FACE_SAMPLES))
    def test_changeset_undeclared_red(self, tmp_path: Path, changes: str, face: str) -> None:
        changes_file = tmp_path / "changes.txt"
        changes_file.write_text(changes, encoding="utf-8")
        proc = _run_guard(
            "--probe-root", str(self._probe_root(tmp_path)),
            "--changes", str(changes_file),
        )
        assert proc.returncode == 1, f"{face} face: undeclared changeset must be red:\n{proc.stdout}"
        assert "wall-registry-change-undeclared" in proc.stderr, (
            f"{face} face: 判词 wall-registry-change-undeclared 缺席"
        )

    def test_changeset_declared_clean(self, tmp_path: Path) -> None:
        changes_file = tmp_path / "changes.txt"
        changes_file.write_text(self._FACE_SAMPLES[0][0], encoding="utf-8")
        proc = _run_guard(
            "--probe-root", str(REPO_ROOT),
            "--changes", str(changes_file),
            "--changes-text", f"note: # {DECLARATION_MARKER}",
        )
        assert proc.returncode == 0, f"declared changeset must pass:\n{proc.stderr}"

    def test_changeset_declaration_needs_comment_line_form(self, tmp_path: Path) -> None:
        """声明通道在案：--changes-text 注释行形态被守卫采认（判词绿）。

        裸字样是否另计为声明属守卫 F2 钉树的判词口径（契约测试只锁在案
        通道，不反向钉死判词内部实现——判词只增不改）。
        """
        changes_file = tmp_path / "changes.txt"
        changes_file.write_text(self._FACE_SAMPLES[0][0], encoding="utf-8")
        root = self._probe_root(tmp_path)
        undeclared = _run_guard("--probe-root", str(root), "--changes", str(changes_file))
        assert undeclared.returncode == 1
        declared = _run_guard(
            "--probe-root", str(root), "--changes", str(changes_file),
            "--changes-text", f"note: # {DECLARATION_MARKER}",
        )
        assert declared.returncode == 0, "inline '# ' comment form must count as declaration"


class TestPRDiffPerFaceDeclaration:
    """--pr-diff 声明判定 per-face 语义锁（round-3 收口，守卫直呼）。

    - 每个被触登记面文件的新增行各须有精确声明行（per-face）；
    - 非登记面文件（README）的声明行不洗白任何被触面（round-3 洗白根因
      收口——判词按被触面逐面执法）；
    - --changes-text 全局通道对整个变更集有效（PR body 人侧通道）；
    - summary.added_lines 只计 ``+`` 行（diff 文件头不入计数——计数面
      语义稳定，供 CI 仪表读取）。
    """

    @staticmethod
    def _two_face_diff(second_face_declared: bool, readme_declared: bool) -> str:
        def _block(path: str, body: str) -> str:
            return (
                f"diff --git a/{path} b/{path}\n"
                f"--- a/{path}\n"
                f"+++ b/{path}\n"
                f"@@ -1,2 +1,3 @@\n"
                f" context\n{body}"
            )
        decl = f"+# {DECLARATION_MARKER}\n"
        plain = "+touched\n"
        parts = [_block("docs/specs/foreman-caps.v1.toml", decl)]
        parts.append(_block(
            "scripts/team/check_seat_caps.py",
            decl if second_face_declared else plain,
        ))
        if readme_declared:
            parts.append(_block("README.md", decl))
        return "\n".join(parts) + "\n"

    def _guard_on_diff(self, tmp_path: Path, diff: str, inline: str = "") -> subprocess.CompletedProcess[str]:
        diff_file = tmp_path / "probe.diff"
        diff_file.write_text(diff, encoding="utf-8")
        return _run_guard("--pr-diff", str(diff_file), *(["--changes-text", inline] if inline else []))

    def test_per_face_missing_in_second_face_is_red(self, tmp_path: Path) -> None:
        proc = self._guard_on_diff(tmp_path, self._two_face_diff(False, False))
        assert proc.returncode == 1
        assert "scripts/team/check_seat_caps.py" in proc.stderr, "缺声明面必须点名"
        assert "wall-registry-change-undeclared" in proc.stderr

    def test_both_faces_declared_is_green(self, tmp_path: Path) -> None:
        proc = self._guard_on_diff(tmp_path, self._two_face_diff(True, False))
        assert proc.returncode == 0, proc.stderr

    def test_readme_declaration_does_not_launder(self, tmp_path: Path) -> None:
        """round-3 洗白探针：README 声明行 + 第二面无声明 → 仍红。"""
        proc = self._guard_on_diff(tmp_path, self._two_face_diff(False, True))
        assert proc.returncode == 1, "非登记面声明不得洗白被触面的缺声明"
        assert "wall-registry-change-undeclared" in proc.stderr

    def test_changes_text_global_channel_is_green(self, tmp_path: Path) -> None:
        """全局通道：PR body 声明 → 两面全免（per-face 文件内通道并存）。"""
        proc = self._guard_on_diff(
            tmp_path, self._two_face_diff(False, False),
            inline=f"PR body: {DECLARATION_MARKER}",
        )
        assert proc.returncode == 0, proc.stderr

    def test_added_lines_summary_counts_plus_lines_only(self, tmp_path: Path) -> None:
        diff_file = tmp_path / "probe.diff"
        diff_file.write_text(self._two_face_diff(True, False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / CAPS_GUARD_SCRIPT),
             "--pr-diff", str(diff_file), "--json"],
            capture_output=True, text=True, timeout=120, cwd=str(REPO_ROOT),
        )
        import json as _json
        payload = _json.loads(proc.stdout)
        # 两文件：声明行 2（其余是 context 行）；diff 头 2 不入计数。
        assert payload["summary"]["added_lines"] == 2, (
            f"added_lines must count only '+' lines (diff headers excluded): "
            f"{payload['summary']}"
        )


def _step_shell_lines() -> list[str]:
    """CI changeset 步 run 块逐行提取（真 shell 步原文——端到端复演的真源）。

    端到端负例复演 CI 步 shell 本体（round-3 收口）：从真 workflow 切出
    changeset 步的 run 块（``run: |`` 续行），逐行原样回放——接线锁断言
    「步里写了什么」，本切片保证「跑的就是写的那段」。
    """
    steps = _caps_changeset_steps()
    assert len(steps) == 1, "changeset guard step missing"
    # _steps() 已把 run 块拼成单行（换行归空格）；端到端需要原文逐行，
    # 故直接从 workflow 文本切 run 块（定界面与 _steps 同形：name 行 → 下一 step）。
    text = _ci_text()
    m = re.search(
        r"^      - name: Caps-gate changeset guard \(PR only\)\n"
        r"(?:.+\n)*?        run: \|\n((?:          .*\n?)+)",
        text, re.M,
    )
    assert m, "changeset step run block not found in the real workflow"
    return [ln[10:] if ln.startswith("          ") else ln for ln in m.group(1).splitlines()]


def _run_step_shell(
    step_lines: list[str], workdir: Path, env_extra: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    """复演 CI 步 shell：表达式注入＋逐行落盘，bash 执行（步内命令原样生效）。

    CI 步的 run: | 块即一个 bash 脚本；GitHub 先做 ``${{ }}`` 表达式替换
    再交给 bash——复演必须先走同一替换面（base sha 事件语境由调用方注入），
    否则 bad substitution 的死法冒充判词红。替换后的行集落盘执行，退出码
    即 CI 步退出码。GH_TOKEN/事件语境由调用方注入。
    """
    import os
    exprs = env_extra.pop("_PROBE_EXPRS", {})
    resolved: list[str] = []
    for ln in step_lines:
        for key, val in exprs.items():
            ln = ln.replace("${{ " + key + " }}", val)
        resolved.append(ln)
    script = workdir / "ci-step.sh"
    script.write_text("\n".join(resolved) + "\n", encoding="utf-8")
    env = dict(os.environ)
    env.update(env_extra)
    env.setdefault("GH_TOKEN", "")
    return subprocess.run(
        ["bash", str(script)],
        capture_output=True, text=True, timeout=120, cwd=str(workdir),
        env=env,
    )


class TestChangesetGuardStepShell:
    """端到端常驻负例（round-3 收口）：tmp 仓复演 CI changeset 步 shell 本体。

    round-3 实证死因：接线锁只断言步里「写了什么」，raw 前置通道从未被执行
    过——步 shell 的真行为（body 声明永远到不了判词）无任何测试覆盖。本族
    在 tmp git 仓（git init＋两 commit）逐态复演步 shell，退出码即判词：
    - 未声明 commit＋body 无声明 → exit 1（判词红——变更集守卫执法在案）；
    - 未声明 commit＋body 有声明 → exit 0（--changes-text 通道接通证明）；
    - 已声明 commit → exit 0（文件内声明通道）；
    - README 声明洗白探针 → exit 1（per-face 收窄——非登记面声明不洗白）。
    """

    def _tmp_repo(self, tmp_path: Path) -> Path:
        """tmp git 仓：caps 注册面快照两 commit（base＋被触改动）。

        步 shell 的 git diff base...HEAD 面向真 commit——负例必须以已提交
        形态进 diff（round-3 的「已提交变更可判」缺口正是死在未提交探针）。
        """
        import os as _os
        root = tmp_path / "repo"
        root.mkdir()
        env_common = {
            "GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
            "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com",
        }
        def _git(*args: str) -> None:
            subprocess.run(
                ["git", *args], cwd=str(root), check=True, capture_output=True,
                env={**{k: v for k, v in _os.environ.items() if not k.startswith("GIT_")}, **env_common},
            )
        _git("init", "-q", "-b", "main")
        # base commit：caps 快照（剔除常驻声明行——变更集声明只认 diff 新增行）
        (root / "docs" / "specs").mkdir(parents=True)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "scripts" / "team").mkdir(parents=True)
        caps_text = (REPO_ROOT / "docs/specs/foreman-caps.v1.toml").read_text(encoding="utf-8")
        (root / "docs/specs/foreman-caps.v1.toml").write_text(
            "\n".join(ln for ln in caps_text.splitlines() if DECLARATION_MARKER not in ln),
            encoding="utf-8",
        )
        (root / ".github/workflows/team.yml").write_text(
            (REPO_ROOT / ".github/workflows/team.yml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (root / "README.md").write_text("# probe repo\n", encoding="utf-8")
        # 步 shell 调 scripts/team/check_seat_caps.py（repo 相对路径）——
        # CI checkout 面含守卫本体，tmp 仓同形（当前工作区形态逐字复制；
        # caps 快照不携常驻声明行，guard 副本不被步 shell 触及任何登记面）。
        (root / "scripts/team/check_seat_caps.py").write_text(
            (REPO_ROOT / "scripts/team/check_seat_caps.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        budgets = (REPO_ROOT / "scripts/team/lint_workflow_budgets.py").read_text(encoding="utf-8")
        (root / "scripts/team/lint_workflow_budgets.py").write_text(budgets, encoding="utf-8")
        _git("add", "-A")
        _git("commit", "-qm", "base")
        # base commit sha 记录（后续 update-ref 用——base 恒指 base commit，
        # 不随被触 commit 数漂移）。
        base_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(root),
            capture_output=True, text=True, check=True,
            env={**{k: v for k, v in _os.environ.items() if not k.startswith("GIT_")}, **env_common},
        ).stdout.strip()
        (tmp_path / "base-sha.txt").write_text(base_sha, encoding="utf-8")
        return root

    def _commit_undeclared_change(self, root: Path, face_rel: str = "docs/specs/foreman-caps.v1.toml") -> None:
        """被触 commit：登记面文件追加一行（未带声明）——待判变更集。"""
        p = root / face_rel
        p.write_text(p.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-qm", "touch face"],
            cwd=str(root), check=True, capture_output=True,
            env={
                "PATH": __import__("os").environ["PATH"],
                "GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
                "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com",
            },
        )

    def _run_in_repo(self, tmp_path: Path, pr_body: str) -> subprocess.CompletedProcess[str]:
        """在 tmp 仓内复演步 shell（checkout 面＝tmp 仓自身，git diff/gh 环境注入）。

        步 shell 逐行执行；checkout／setup-python 两 uses 步不入复演面
        （uses 步由 Actions runtime 执行，非 run 块语义）。gh pr view 以
        stub 替身承接（tmp 仓无真 PR——只取 body 文本这一输入面）。
        """
        root = tmp_path / "repo"
        lines = _step_shell_lines()
        # gh pr view 替身：stdout=body 文本（单值 --jq '.body' 语义）。
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir(exist_ok=True)
        gh_stub = bin_dir / "gh"
        gh_stub.write_text(
            "#!/usr/bin/env bash\nprintf '%s' \"$PROBE_PR_BODY\"\n",
            encoding="utf-8",
        )
        gh_stub.chmod(0o755)
        # RUNNER_TEMP 落 tmp（步 shell 写 diff 的唯一路径）。
        runner_temp = tmp_path / "runner-temp"
        runner_temp.mkdir(exist_ok=True)
        # CI 语境：origin/<base_ref> 存在（Actions checkout 产生的远端 ref），
        # 步 shell 首选路径生效；merge-base(diff 两点省略) ＝ base。tmp 仓把
        # origin/main 打在 base commit 上（本地无真远端，ref 文件同形）。
        base_sha = (tmp_path / "base-sha.txt").read_text(encoding="utf-8").strip()
        subprocess.run(
            ["git", "update-ref", "refs/remotes/origin/main", base_sha],
            cwd=str(root), check=True, capture_output=True,
        )
        env_extra = {
            "PATH": f"{bin_dir}:{__import__('os').environ['PATH']}",
            "RUNNER_TEMP": str(runner_temp),
            "PROBE_PR_BODY": pr_body,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_BASE_REF": "main",
            "GITHUB_EVENT_NAME": "pull_request",
            # GitHub 表达式替换面（Actions 先替换再交 bash——复演同形）。
            "_PROBE_EXPRS": {
                "github.base_ref": "main",
                "github.event.pull_request.base.sha": base_sha,
                "github.event.pull_request.number": "977",
                "github.token": "probe-token",
            },
        }
        proc = _run_step_shell(lines, root, env_extra)
        return proc

    def test_undeclared_commit_body_without_declaration_is_red(self, tmp_path: Path) -> None:
        """态 1（负例）：未声明 commit＋body 无声明 → 步 shell exit 1。"""
        self._tmp_repo(tmp_path)
        root = tmp_path / "repo"
        self._commit_undeclared_change(root)
        proc = self._run_in_repo(tmp_path, pr_body="fix: touch the caps registry, nothing special")
        assert proc.returncode == 1, (
            f"undeclared commit + declaration-free body must be red "
            f"(round-3 死通道实证形态):\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
        assert "wall-registry-change-undeclared" in proc.stderr, "判词缺席"

    def test_undeclared_commit_body_with_declaration_is_green(self, tmp_path: Path) -> None:
        """态 2（body 通道接通证明）：未声明 commit＋body 有声明 → exit 0。

        round-3 实证：raw 前置形态下同输入恒 exit 1（声明到不了判词）；
        --changes-text 通道下必绿——本测试是「通道接通」的常驻锁。
        """
        self._tmp_repo(tmp_path)
        root = tmp_path / "repo"
        self._commit_undeclared_change(root)
        proc = self._run_in_repo(
            tmp_path,
            pr_body=f"wall-registry-change: true\n\nfix: touch the caps registry",
        )
        assert proc.returncode == 0, (
            f"body declaration via --changes-text must be green "
            f"(dead-channel regression = red):\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )

    def test_declared_commit_is_green(self, tmp_path: Path) -> None:
        """态 3（文件内通道）：已声明 commit（+ 行带声明）→ exit 0。"""
        root = self._tmp_repo(tmp_path)
        p = root / "docs/specs/foreman-caps.v1.toml"
        p.write_text(
            p.read_text(encoding="utf-8") + f"\n# {DECLARATION_MARKER}\n# touched\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-qm", "declared touch"],
            cwd=str(root), check=True, capture_output=True,
            env={
                "PATH": __import__("os").environ["PATH"],
                "GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
                "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com",
            },
        )
        proc = self._run_in_repo(tmp_path, pr_body="no declaration in body")
        assert proc.returncode == 0, (
            f"declared commit must be green:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )

    def test_readme_declaration_laundering_is_red(self, tmp_path: Path) -> None:
        """态 4（洗白收口）：未声明 commit＋声明行只落在 README → exit 1。

        round-3 洗白实证根因收口：声明面 per-face 收窄后，非登记面文件的
        声明行不在任何被触登记面的满足面内——守卫本体/登记面的未声明
        改动不再能被 README 声明洗白。
        """
        self._tmp_repo(tmp_path)
        root = tmp_path / "repo"
        self._commit_undeclared_change(root)
        readme = root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + f"# {DECLARATION_MARKER}\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-qm", "readme declaration"],
            cwd=str(root), check=True, capture_output=True,
            env={
                "PATH": __import__("os").environ["PATH"],
                "GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
                "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com",
            },
        )
        proc = self._run_in_repo(tmp_path, pr_body="declaration lives in README only")
        assert proc.returncode == 1, (
            f"README-only declaration must NOT launder an undeclared "
            f"registry-face change:\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
        assert "wall-registry-change-undeclared" in proc.stderr, "判词缺席"

#!/usr/bin/env python3
"""caps-gate 守卫：foreman-caps.v1.toml 骨架面执法（F2 落树）。

登记真源＝docs/specs/foreman-caps.v1.toml；本脚本零硬编码席位/键集/预算不变
式——席位集、键集、每席 budgets 键集、不变式全部读 TOML 的 [lock]/[guard] 表，
表漂移或缺席即环境错误（fail-loud，永不禁用默认放行）。

判词常量族（首批七条，seat-gates §5/§1.3 定死，只增不改）：
  caps-schema-drift            TOML 键集/席位集与 [lock] 登记面不一致
  seat-unknown-key             席位/门段出现未登记键
  seat-missing-key             席位段缺必填键（缺席整段缺席=missing 同判词）
  budget-invariant-violation   预算序约束/总包络/公式违反（声明式机求值）
  bare-droid-exec              team.yml 会话步出现裸 droid exec 不经包装器
  wall-registry-change-undeclared
                               触及登记面/守卫本体/CI 载体的变更集无声明行
  wrapper-bypass               已登记包装器席位的会话步不经包装器调用

F2 骨架期口径（AGENTS.md 边界）：bare-droid-exec / wrapper-bypass 的
[guard.wrapper_mandate] 现登记三席（lead/validator/replan）现状已包装——真树
零违规面，本批对真树实跑必须 clean；F3 worker/worker2 接线入册时同批改 TOML
＋契约测试 MANDATE_SEATS 锁，判词对真树生效。

退出码三态（照引擎 check_module_wall.py 形制）：0 clean · 1 violations ·
2 usage/environment error。环境错误面＝fail-closed 收口：登记正本/读入文件
缺席或不可解析、[lock] 执法子表（budget_keys/budget_invariants）缺席或空、
守卫内部类型/键面损坏——任何形态都 exit 2，永不静默绿。

性能口径：全树为文本面扫描（team.yml 4400 行），秒级完成。

声明判词真源（round-2 收口，VAL-CI-001）：只认 PR diff 的新增行，逐行
strip 后与声明行全等（散文提及、常驻标记、删除行、上下文行一概不算）。
全树模式不执法声明判词（常驻声明标记是 --changes 语义，混入全树曾致
未声明变更集恒假绿）——全树专职 schema/不变式/接线执法；声明判词的
真实执法点是变更集模式（--changes 或 --pr-diff），CI 里由 PR 腿
changeset 守卫步喂 base...HEAD diff（接线锁见 tests/test_caps_ci_wiring.py）。

用法：
    check_seat_caps.py                        # 全树执法（默认；零声明判词）
    check_seat_caps.py --probe-root DIR       # tmp 探针树执法（零真树污染）
    check_seat_caps.py --changes FILE         # 变更集模式（name-status 行）
    check_seat_caps.py --pr-diff FILE|-       # PR 变更集模式（git diff 原文）
    check_seat_caps.py --json                 # 机器可读 stdout
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

# —— 判词常量族（首批定死，只增不改；seat-gates §5）——
RULE_CAPS_SCHEMA_DRIFT = "caps-schema-drift"
RULE_SEAT_UNKNOWN_KEY = "seat-unknown-key"
RULE_SEAT_MISSING_KEY = "seat-missing-key"
RULE_BUDGET_INVARIANT = "budget-invariant-violation"
RULE_BARE_DROID_EXEC = "bare-droid-exec"
RULE_WALL_REGISTRY_CHANGE_UNDECLARED = "wall-registry-change-undeclared"
RULE_WRAPPER_BYPASS = "wrapper-bypass"
RULE_FAMILIY = (
    RULE_CAPS_SCHEMA_DRIFT,
    RULE_SEAT_UNKNOWN_KEY,
    RULE_SEAT_MISSING_KEY,
    RULE_BUDGET_INVARIANT,
    RULE_BARE_DROID_EXEC,
    RULE_WALL_REGISTRY_CHANGE_UNDECLARED,
    RULE_WRAPPER_BYPASS,
)

CAPS_TOML = Path("docs/specs/foreman-caps.v1.toml")
TEAM_YML = Path(".github/workflows/team.yml")

# 裸跑形态（照引擎 BARE_DROID 形制；判词只对 [guard.wrapper_mandate] 登记席
# 的声明步执法——F2 骨架期真树三席已包装，零违规面）。
BARE_DROID_RE = re.compile(
    r"timeout\s+--signal=TERM\s+--kill-after=30s\s+\d+s\s+~/.local/bin/droid\s+exec"
)
# 升级闸声明行（变更集文件内注释；行首空白容忍，照引擎 REGISTRY_CHANGE_DECLARATION）。
WALL_REGISTRY_CHANGE_DECLARATION = "wall-registry-change: true"
# 声明判词的注释行全等目标（照引擎「只认注释行形态」口径——新增行 strip 后
# 与此全等才算声明；裸字样行与散文提及一律不算）。
WALL_REGISTRY_CHANGE_DECLARATION_LINE = f"# {WALL_REGISTRY_CHANGE_DECLARATION}"

# 变更集模式下的登记面/守卫本体/CI 载体词表（读 [guard].registry_face_files）。
_SCRIPT_DIR = Path(__file__).resolve().parent

# PR diff 新增行的声明真源（round-2 实证：round-1 的「see the ... convention
# elsewhere」散文句也过了 substring 面匹配——改逐行 strip 后全等）。
_PR_DIFF_ADDED_LINE_RE = re.compile(r"^\+(?!\+\+)")
_PR_DIFF_HUNK_HEADER_RE = re.compile(r"^@@")


def _added_lines_from_pr_diff(diff_text: str) -> list[str]:
    """git diff 原文 → 新增行（剥 ``+`` 前缀；hunk 头/上下文/删除行不入面）。"""
    out: list[str] = []
    for line in diff_text.splitlines():
        if _PR_DIFF_HUNK_HEADER_RE.match(line):
            continue
        if _PR_DIFF_ADDED_LINE_RE.match(line):
            out.append(line[1:])
    return out


def _declaration_satisfied_by_lines(lines: list[str], inline_text: str = "") -> bool:
    """声明判词唯一满足面：某一行 strip 后与注释行形态全等（或显式 --changes-text）。

    照引擎「--changes 判词只认注释行，裸字样不构成声明」口径——新增行
    strip 后须与 ``# wall-registry-change: true`` 全等；散文提及（substring
    面匹配）与裸字样行不算声明——round-2 实证「see the ... convention
    elsewhere」散文句在旧 substring 面匹配下过了，必须红。
    """
    if inline_text and WALL_REGISTRY_CHANGE_DECLARATION in inline_text:
        return True
    target = WALL_REGISTRY_CHANGE_DECLARATION_LINE.strip()
    return any(line.strip() == target for line in lines)

# 不变式比较器：op 词表一次定死；未知 op＝环境错误（防 [lock] 漂移静默缩执法）。
_INVARIANT_OPS = {
    "ge": lambda a, b: a >= b,
    "le": lambda a, b: a <= b,
    "eq": lambda a, b: a == b,
}


def load_caps(root: Path) -> dict[str, Any]:
    path = root / CAPS_TOML
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    except FileNotFoundError:
        raise RuntimeError(f"caps registry missing: {path}") from None
    except tomllib.TOMLDecodeError as exc:
        raise RuntimeError(f"caps registry unparseable: {path}: {exc}") from None


def _eval_invariant(inv: dict[str, Any], budgets: dict[str, Any]) -> str | None:
    """声明式求值一条不变式；操作数缺席＝该席不携带此形态，惰性跳过。"""
    left_vals = [budgets.get(k) for k in inv.get("left", [])]
    if any(v is None for v in left_vals):
        return None
    scale = inv.get("right_scale", 1)
    delta = inv.get("right_delta", 0)
    right_vals = [budgets.get(k) for k in inv.get("right", [])]
    if any(v is None for v in right_vals):
        return None
    op = _INVARIANT_OPS.get(inv.get("op", ""))
    if op is None:
        raise RuntimeError(f"unknown invariant op: {inv.get('op')!r}")
    lhs = sum(left_vals)
    rhs = sum(right_vals) * scale + delta
    if not op(lhs, rhs):
        return f"{inv['id']}: {lhs} vs {rhs} (op={inv['op']})"
    return None


def validate_caps(caps: dict[str, Any]) -> list[str]:
    """Schema＋预算执法（守卫与契约测试共用此实现——牙齿一致）。

    只依赖已解析的 caps dict：契约测试以同一函数对内存变异的坏 TOML 断言必红。
    守卫基础设施（[lock]/[seat]/[gate] 表）缺席/空/子表缺席＝登记正本畸形 →
    RuntimeError（调用方落 exit 2 fail-loud），不降级为普通违规；执法面
    fail-closed：[lock.budget_keys] 逐键必在场（缺＝seat-missing-key 判红），
    budget_invariants 表缺席/空＝RuntimeError——任何「执法面静默缩水」形态
    都不得落到 clean。
    """
    errs: list[str] = []
    lock = caps.get("lock")
    seat_ids: list[str] = (lock or {}).get("seat_ids") or []
    gate_ids: list[str] = (lock or {}).get("gate_ids") or []
    seat_keys: list[str] = (lock or {}).get("seat_keys") or []
    gate_keys: list[str] = (lock or {}).get("gate_keys") or []
    if not isinstance(lock, dict) or not seat_ids or not seat_keys or not gate_ids or not gate_keys:
        raise RuntimeError("[lock] missing or empty (seat_ids/gate_ids/seat_keys/gate_keys)")
    budget_lock = lock.get("budget_keys")
    invariants = lock.get("budget_invariants")
    if not isinstance(budget_lock, dict) or not budget_lock:
        raise RuntimeError("[lock] budget_keys table missing or empty")
    if not isinstance(invariants, list) or not invariants:
        raise RuntimeError("[lock] budget_invariants table missing or empty")

    seats = caps.get("seat")
    if not isinstance(seats, dict) or not seats:
        raise RuntimeError("no [seat.*] tables in registry")

    # 席位集：[lock] 登记集 vs 实际段集，双向漂移同判词。
    for sid in seat_ids:
        if sid not in seats:
            errs.append(f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}] section missing")
    for actual in seats:
        if actual not in seat_ids:
            errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [seat.{actual}] not in lock.seat_ids")

    for sid in seat_ids:
        sec = seats.get(sid)
        if not isinstance(sec, dict):
            # 非 table 席位段（含 array-of-tables 形态）＝登记面损坏，点名红
            # 不静默跳过——执法面对坏形态必须可见。
            if sec is not None:
                errs.append(f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}] not a table")
            continue
        # 键集执法：seat 级已知键（12＋budgets）与子表键集。
        auth = sec.get("authorization")
        verif = sec.get("verification")
        bud = sec.get("budgets")
        for key, val in sec.items():
            if key not in seat_keys:
                errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [seat.{sid}] unknown key {key!r}")
                continue
            if key == "authorization":
                known = set(lock.get("authorization_keys") or [])
                for ak in val:
                    if ak not in known:
                        errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [seat.{sid}.authorization] unknown key {ak!r}")
            elif key == "verification":
                known = set(lock.get("verification_keys") or [])
                for vk in val:
                    if vk not in known:
                        errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [seat.{sid}.verification] unknown key {vk!r}")
            elif key == "budgets":
                if not isinstance(val, dict):
                    errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [seat.{sid}.budgets] not a table")
                    continue
                known = set(budget_lock.get(sid) or [])
                if not known:
                    errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [lock.budget_keys] missing seat {sid!r}")
                for bk in val:
                    if bk not in known:
                        errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [seat.{sid}.budgets] unknown key {bk!r}")
                # 逐键必在场（fail-closed）：[lock.budget_keys] 登记的执法键
                # 缺席＝seat-missing-key——删键缩执法面永不静默 clean。
                for req in known:
                    if req not in val:
                        errs.append(
                            f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}.budgets] missing key {req!r}"
                        )
                # 预算不变式（该席携带全部左/右操作数时才生效）。
                for inv in invariants:
                    applies = inv.get("applies_to")
                    if applies is not None and sid not in applies:
                        continue
                    detail = _eval_invariant(inv, val)
                    if detail:
                        errs.append(
                            f"{RULE_BUDGET_INVARIANT}: [seat.{sid}.budgets] {detail}"
                        )
        # 必填键：12 键中的子表键缺席即 missing（可选缺省键语义归 v4 词表，
        # 骨架期七席全带三子表＋值键）。
        for req in seat_keys:
            if req not in sec:
                errs.append(f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}] missing key {req!r}")
        if not isinstance(auth, dict):
            errs.append(f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}.authorization] missing")
        if not isinstance(verif, dict):
            errs.append(f"{RULE_SEAT_MISSING_KEY}: [seat.{sid}.verification] missing")

    # 零号门段执法（gate_keys/budget 键集同构；gate_ids 双向漂移同判词）。
    gates = caps.get("gate")
    if not isinstance(gates, dict) or not gates:
        raise RuntimeError("no [gate.*] tables in registry")
    for gid in gate_ids:
        if gid not in gates:
            errs.append(f"{RULE_SEAT_MISSING_KEY}: [gate.{gid}] section missing")
    for actual in gates:
        if actual not in gate_ids:
            errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [gate.{actual}] not in lock.gate_ids")
    gate_budget_lock: dict[str, Any] = {
        k.removeprefix("gate:"): v for k, v in budget_lock.items() if k.startswith("gate:")
    }
    for gid in gate_ids:
        sec = gates.get(gid)
        if not isinstance(sec, dict):
            if sec is not None:
                errs.append(f"{RULE_SEAT_MISSING_KEY}: [gate.{gid}] not a table")
            continue
        known_budget = set(gate_budget_lock.get(gid) or [])
        for key, val in sec.items():
            if key not in gate_keys:
                errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [gate.{gid}] unknown key {key!r}")
                continue
            if key == "budgets":
                if not isinstance(val, dict):
                    errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [gate.{gid}.budgets] not a table")
                    continue
                if not known_budget:
                    errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [lock.budget_keys] missing gate {gid!r}")
                for bk in val:
                    if bk not in known_budget:
                        errs.append(f"{RULE_SEAT_UNKNOWN_KEY}: [gate.{gid}.budgets] unknown key {bk!r}")
                for req in known_budget:
                    if req not in val:
                        errs.append(
                            f"{RULE_SEAT_MISSING_KEY}: [gate.{gid}.budgets] missing key {req!r}"
                        )
        for req in gate_keys:
            if req not in sec:
                errs.append(f"{RULE_SEAT_MISSING_KEY}: [gate.{gid}] missing key {req!r}")

    return errs


def _check_workflow_steps(caps: dict[str, Any], root: Path) -> list[str]:
    """bare-droid-exec／wrapper-bypass：只对 [guard.wrapper_mandate] 登记席执法。

    F2 骨架期口径：登记三席现状已包装（AGENTS.md），真树零违规面——本判词族
    骨架即定义、F3 接线入册后对真树生效；mandate 表缺席/漂移＝环境错误。
    """
    errs: list[str] = []
    mandate = caps.get("guard", {}).get("wrapper_mandate") or {}
    if not mandate:
        errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [guard.wrapper_mandate] empty")
        return errs
    runner = (caps.get("guard", {}).get("wrapper_runner") or "").strip()
    if not runner:
        errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [guard].wrapper_runner missing")
        return errs
    for seat, spec in mandate.items():
        steps = spec.get("steps") or []
        wf_path = spec.get("workflow") or ""
        text = (root / wf_path).read_text(encoding="utf-8") if wf_path else ""
        for step in steps:
            chunk = _step_chunk(text, step)
            if not chunk:
                errs.append(f"{RULE_SEAT_MISSING_KEY}: workflow step not found for seat {seat!r}: {step!r}")
                continue
            if BARE_DROID_RE.search(chunk):
                errs.append(f"{RULE_BARE_DROID_EXEC}: seat {seat!r} step {step!r} runs bare droid exec")
            elif runner not in chunk:
                errs.append(f"{RULE_WRAPPER_BYPASS}: seat {seat!r} step {step!r} must invoke {runner}")
    return errs


def _step_chunk(text: str, step_name: str) -> str:
    needle = f"name: {step_name}"
    pos = text.find(needle)
    if pos < 0:
        return ""
    end = text.find("\n      - name:", pos + len(needle))
    return text[pos : end if end > 0 else len(text)]


def _read_changes(path: str) -> list[tuple[str, str]]:
    if path == "-":
        lines = sys.stdin.read().splitlines()
    else:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    out: list[tuple[str, str]] = []
    for line in lines:
        if not line.strip():
            continue
        parts = line.split("\t", 1)
        out.append((parts[0].strip(), parts[1].strip() if len(parts) > 1 else ""))
    return out


def validate_changeset(
    caps: dict[str, Any],
    changes: list[tuple[str, str]],
    *,
    root: Path,
    added_lines: list[str],
    inline_text: str = "",
) -> list[str]:
    """变更集模式：改登记面/守卫本体/CI 载体而变更集新增行无声明行 → 判词红。

    与全树模式共用词表（registry_face_files）；声明真源由调用方给定——
    --pr-diff 模式＝PR diff 新增行（CI 真实执法点，已提交变更可判），
    --changes 模式＝工作区文本减 HEAD 文本的 diff 新增行（探针负例面）。
    常驻声明标记不满足任何模式（那是旧全树语义混入，VAL-CI-001 round-2
    收口）；散文提及不算——逐行 strip 全等是唯一满足面。
    """
    errs: list[str] = []
    face_files = caps.get("guard", {}).get("registry_face_files") or []
    if not face_files:
        errs.append(f"{RULE_CAPS_SCHEMA_DRIFT}: [guard].registry_face_files empty")
        return errs
    touched = [p for status, p in changes for f in face_files if p == f or p.endswith(f"/{f}")]
    declared = _declaration_satisfied_by_lines(added_lines, inline_text)
    if touched and not declared:
        errs.append(
            f"{RULE_WALL_REGISTRY_CHANGE_UNDECLARED}: registry-face changeset "
            f"({', '.join(touched)}) lacks '{WALL_REGISTRY_CHANGE_DECLARATION}' "
            "declaration among added lines"
        )
    return errs


def _added_lines(root: Path, changes: list[tuple[str, str]]) -> list[str]:
    """--changes 模式声明真源：工作区文本减 HEAD 文本的 diff 新增行（裸文本）。

    变更集条目逐文件取 unified diff ＋号行并剥 ``+`` 前缀（与 --pr-diff 面
    同一裸文本形态）；不可得（路径缺席于 diff 面或读不出）＝该文件零新增
    行——常驻声明行不自动满足本次变更集。临时子进程只读（git show 至
    stdout，零写盘）。
    """
    added: list[str] = []
    seen: set[str] = set()
    for _status, path in changes:
        if path in seen:
            continue
        seen.add(path)
        old = ""
        try:
            old = subprocess.run(
                ["git", "show", f"HEAD:{path}"],
                cwd=str(root), capture_output=True, text=True, timeout=30,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            old = ""
        new_path = root / path
        try:
            new = new_path.read_text(encoding="utf-8")
        except OSError:
            new = ""
        diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0))
        added.extend(line[1:] for line in diff[2:] if line.startswith("+") and not line.startswith("+++"))
    return added


def _declaration_in_added_lines(added_lines: list[str], inline_text: str = "") -> bool:
    """兼容别名（F2 钉树调用面）：现真源＝给定新增行的逐行全等面。"""
    return _declaration_satisfied_by_lines(added_lines, inline_text)


def _declaration_in_changeset(changes: list[tuple[str, str]], root: Path, inline_text: str = "") -> bool:
    """--changes 模式声明判定：工作区减 HEAD 的 diff 新增行。"""
    return _declaration_satisfied_by_lines(_added_lines(root, changes), inline_text)


def run_full(root: Path) -> tuple[list[str], dict[str, Any]]:
    """全树模式：schema/不变式/接线执法专职（零声明判词——round-2 语义修正）。

    声明判词的消费面只剩变更集模式（--changes 探针面＋--pr-diff CI 面）；
    全树不再读 TOML 常驻标记——那曾把四个墙本体文件的常驻声明行当成
    每次变更集的满足面，未声明变更恒假绿（VAL-CI-001 round-2 实证）。
    """
    caps = load_caps(root)
    errs = validate_caps(caps)
    summary: dict[str, Any] = {"mode": "full-tree", "seats": len(caps.get("seat") or {}), "violations": len(errs)}

    team_path = root / TEAM_YML
    if not team_path.exists():
        raise RuntimeError(f"workflow file missing: {TEAM_YML}")
    # 判词族骨架期口径：bare-droid-exec/wrapper-bypass 只对 [guard.wrapper_mandate]
    # 登记席的声明步执法（F3 接线入册后判词面扩到 worker/worker2——AGENTS.md F2
    # 边界：真树 worker 裸跑现状待 F3 废止，不进本批判词面）。
    errs.extend(_check_workflow_steps(caps, root))
    summary["mode"] = "full-tree"
    summary["violations"] = len(errs)
    summary["rules"] = sorted({e.split(":", 1)[0] for e in errs})
    return errs, summary


def run_probe(root: Path) -> tuple[list[str], dict[str, Any]]:
    caps = load_caps(root)
    errs = validate_caps(caps)
    summary: dict[str, Any] = {"mode": "probe-root", "seats": len(caps.get("seat") or {})}
    team_path = root / TEAM_YML
    if not team_path.exists():
        raise RuntimeError(f"workflow file missing: {TEAM_YML}")
    errs.extend(_check_workflow_steps(caps, root))
    summary["violations"] = len(errs)
    summary["rules"] = sorted({e.split(":", 1)[0] for e in errs})
    return errs, summary


def run_changes(root: Path, changes_file: str, inline_text: str = "") -> tuple[list[str], dict[str, Any]]:
    """--changes 模式（探针负例面）：声明真源＝工作区减 HEAD 的 diff 新增行。"""
    caps = load_caps(root)
    changes = _read_changes(changes_file)
    errs = validate_changeset(
        caps, changes, root=root,
        added_lines=_added_lines(root, changes), inline_text=inline_text,
    )
    errs.extend(validate_caps(caps))
    summary: dict[str, Any] = {
        "mode": "changeset",
        "changed": len(changes),
        "violations": len(errs),
        "rules": sorted({e.split(":", 1)[0] for e in errs}),
    }
    return errs, summary


def read_pr_diff(path: str) -> str:
    """PR diff 原文读入（``-``＝stdin；缺席＝环境错误 fail-loud）。"""
    try:
        if path == "-":
            return sys.stdin.read()
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"pr-diff file unreadable: {path}: {exc}") from None


def run_pr_diff(root: Path, diff_file: str, inline_text: str = "") -> tuple[list[str], dict[str, Any]]:
    """PR 变更集模式（CI 真实执法点）：声明真源＝PR diff 新增行。

    CI 的 PR 腿 changeset 守卫步以 ``git diff <base>...HEAD`` 落盘喂入
    （接线锁 tests/test_caps_ci_wiring.py）；已提交的未声明变更（工作区
    与 HEAD 同文，--changes 面恒零新增行）由此可判——VAL-CI-001 round-2
    缺口的真实执法点。
    """
    caps = load_caps(root)
    diff_text = read_pr_diff(diff_file)
    added = _added_lines_from_pr_diff(diff_text)
    changes = _read_changes_pr_diff(diff_text)
    errs = validate_changeset(caps, changes, root=root, added_lines=added, inline_text=inline_text)
    errs.extend(validate_caps(caps))
    summary: dict[str, Any] = {
        "mode": "pr-diff",
        "changed": len(changes),
        "added_lines": len(added),
        "violations": len(errs),
        "rules": sorted({e.split(":", 1)[0] for e in errs}),
    }
    return errs, summary


def _read_changes_pr_diff(diff_text: str) -> list[tuple[str, str]]:
    """git diff 原文 → (状态, 路径) 变更集条目（``+++ b/<path>`` 行取 head 面）。"""
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for m in re.finditer(r"^diff --git a/(\S+) b/(\S+)$", diff_text, re.M):
        path = m.group(2)
        if path not in seen:
            seen.add(path)
            out.append(("M", path))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="caps-gate: foreman seat caps registry guard")
    p.add_argument("--probe-root", default=None, help="operate on this tree (tmp probe trees)")
    p.add_argument("--changes", default=None, help="changeset mode: file with git name-status lines")
    p.add_argument("--pr-diff", default=None, help="PR changeset mode: git diff (base...HEAD) text; '-' = stdin")
    p.add_argument("--changes-text", default=None, help="inline changeset text (declaration scan)")
    p.add_argument("--json", action="store_true", help="machine-readable summary on stdout")
    args = p.parse_args(argv)

    if args.changes is not None and args.pr_diff is not None:
        p.error("--changes and --pr-diff are mutually exclusive")

    root = Path(args.probe_root).resolve() if args.probe_root else Path.cwd()
    try:
        if args.pr_diff is not None:
            errs, summary = run_pr_diff(root, args.pr_diff, args.changes_text or "")
        elif args.changes is not None:
            errs, summary = run_changes(root, args.changes, args.changes_text or "")
        elif args.probe_root:
            errs, summary = run_probe(root)
        else:
            errs, summary = run_full(root)
    except RuntimeError as exc:
        print(f"caps-gate environment error: {exc}", file=sys.stderr)
        return 2
    except (OSError, TypeError, ValueError, KeyError) as exc:
        # 环境错误三态执法（fail-loud）：读文件失败/类型畸形/键面损坏不得
        # 落成 exit 1（与策略违规不可区分）更不得静默绿——统一 exit 2。
        print(f"caps-gate environment error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"summary": summary, "violations": errs}, ensure_ascii=False, indent=2))
    elif errs:
        print("caps-gate violations:", *errs, sep="\n", file=sys.stderr)
    else:
        print(f"caps-gate clean: {summary.get('mode')} seats={summary.get('seats')}")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())

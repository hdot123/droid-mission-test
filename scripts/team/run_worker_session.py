#!/usr/bin/env python3
"""Worker-seat caps enforcement face (wall-v3 skeleton F3).

预算与配置的唯一来源＝docs/specs/foreman-caps.v1.toml（门清单登记真源）：
预算从 [seat.worker.budgets] 读（零预算字面量，900s 硬编码废止）；会话级
配置从门清单确定性生成（工具白名单／写目标预授权／令牌 scope 三节，落
session-config.json，可复演、可重解析）。本模块是 wrapper-bypass 判词的
机器面：worker/worker2 会话经 run_droid_session.py --role worker 进入（会话
步形制对齐 lead/validator 接线口径），本模块在其中承载工人席执法：

- 拒启 fail-loud（exit 2，会话永不启动）：门清单缺席/畸形、[seat.worker]
  段缺席、droid_wall_sec 缺失、token_scope 缺失、探针登记缺席、生成配置
  重解析失败、GNU timeout 不可用。
- 令牌 scope 最小化：会话子进程 GITHUB_TOKEN/GH_TOKEN 显式置空（零令牌
  会话面是门清单登记的 authorization 事实，机器化不靠外层自觉）。
- 越界写判红（out-of-scope-write）：会话窗口内写入工作区而目标不在
  [seat.worker] artifacts workspace-write 登记面与卡面 allowed 集合内——
  包装器记录判红（干净会话据此判 exit 1；墙杀会话保持 124 证据通道）。

production 入口＝run_droid_session.run_session(role="worker")；本模块无
独立 CLI（唯一入口纪律——旁路 CLI 即第二个入口面）。
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import tomllib
from pathlib import Path
from typing import Any

# 生成物 schema 版本（一次定死；演进走同批改锁——parse 与 build 共用本常量）。
SESSION_CONFIG_VERSION = "worker-session-config.v1"
SESSION_CONFIG_NAME = "session-config.json"
# 包装器自有写位的机器可读声明（M2 同向锁 VAL-DEF-001）：包装器在会话启动
# 窗口内写且只写这一类生成物；必死 canary 的排除集从本声明派生，两边漂移
# 即红。增/改名或删减写位须先改本声明再同批改 canary 派生面，禁止第二份
# 手工名单（名单同源是锁成立的前提）。
WRAPPER_WRITES_DECLARATION = {
    "schema_version": SESSION_CONFIG_VERSION,
    # 写点单源：本项直接是 SESSION_CONFIG_NAME（非手写复述）；_worker_write
    # 在落盘前按此声明校验文件名，未声明的写点必拒启（DL-1/2 方向锁）。
    "session_artifacts": (SESSION_CONFIG_NAME,),
}


def _worker_write(path: Path, text: str) -> None:
    """包装器唯一写点助手：写前校验文件名在声明集（方向变异必红）。

    生产写点必须经此助手落盘；旁路 `Path(...).write_text(...)` 既不会被
    计作已声明生成物也会破坏 test_defense_lines_contract 的 AST 绑定判据。
    """
    declared = WRAPPER_WRITES_DECLARATION["session_artifacts"]
    if path.name not in declared:
        raise WorkerRefuseLaunch(f"undeclared wrapper write: {path.name}")
    path.write_text(text, encoding="utf-8")
# 写位沙盒注入面（W-19 根治）：session-config.json 落位目录由环境注入——
# CI worker/worker2 步注入 $RUNNER_TEMP 派生沙盒目录；未注入回退 cwd（存量
# 调用面兼容形态）。真树根恒零生成物（canary 对 REPO_ROOT/session-config.json
# 断不存在——落位入沙盒后该断言语义恒真，不再靠事后清理维持）。
SESSION_DIR_ENV = "FOREMAN_SESSION_DIR"
# 门清单登记正本缺省位（FOREMAN_WORKER_CAPS 可指探针树/换入树）。
DEFAULT_CAPS = "docs/specs/foreman-caps.v1.toml"

# 令牌 scope 最小化注入面：会话子进程的 GitHub 令牌一律置空。
SESSION_ZEROED_TOKENS = ("GITHUB_TOKEN", "GH_TOKEN")

# 判词常量（对齐 caps-gate 判词族口径；只增不改）。
RULE_BARE_DROID_EXEC = "bare-droid-exec"
RULE_OUT_OF_SCOPE_WRITE = "out-of-scope-write"

# 越界写扫描的噪声排除面（VCS/工具缓存——非会话写目标语义）。
_SCAN_EXCLUDED_PREFIXES = (".git/", ".factory/", ".venv/", "node_modules/")
_SCAN_EXCLUDED_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}

_SESSION_CONFIG_REQUIRED = (
    "role",
    "registry_file",
    "budgets",
    "tools_allow",
    "write_face",
    "token_policy",
    "probe_registration",
)


class WorkerRefuseLaunch(RuntimeError):
    """拒启（fail-loud exit 2）：门清单面缺失/畸形，会话永不启动。"""


def load_caps(caps_path: Path) -> dict[str, Any]:
    try:
        with open(caps_path, "rb") as fh:
            return tomllib.load(fh)
    except FileNotFoundError:
        raise WorkerRefuseLaunch(f"caps registry missing: {caps_path}") from None
    except tomllib.TOMLDecodeError as exc:
        raise WorkerRefuseLaunch(f"caps registry unparseable: {caps_path}: {exc}") from None


def seat_section(caps: dict[str, Any], role: str) -> dict[str, Any]:
    seats = caps.get("seat")
    if not isinstance(seats, dict) or not seats:
        raise WorkerRefuseLaunch("[seat.*] missing from caps registry")
    sec = seats.get(role)
    if not isinstance(sec, dict):
        raise WorkerRefuseLaunch(f"[seat.{role}] section missing from caps registry")
    return sec


def seat_budget_wall_sec(caps: dict[str, Any], role: str) -> int:
    """droid 墙＝[seat.<role>.budgets].droid_wall_sec（预算唯一来源）。"""
    budgets = seat_section(caps, role).get("budgets")
    if not isinstance(budgets, dict):
        raise WorkerRefuseLaunch(f"[seat.{role}.budgets] missing from caps registry")
    wall = budgets.get("droid_wall_sec")
    if not isinstance(wall, int) or isinstance(wall, bool) or wall <= 0:
        raise WorkerRefuseLaunch(
            f"[seat.{role}.budgets] droid_wall_sec missing or invalid: {wall!r}"
        )
    return wall


def default_caps_path() -> Path:
    """门清单正本解析位（FOREMAN_WORKER_CAPS 覆盖面与缺省面共用此单源）。"""
    return Path(os.environ.get("FOREMAN_WORKER_CAPS", DEFAULT_CAPS))


def registry_wall_sec(role: str) -> int:
    """执法墙单源入口：从门清单登记正本读 [seat.<role>.budgets].droid_wall_sec。

    会话执法链（build_droid_timeout_cmd→budget_resolve）经本函数取值——
    预算唯一来源＝门清单 TOML，default_budgets 账面切片不承载执法值。
    """
    return seat_budget_wall_sec(load_caps(default_caps_path()), role)


def probe_registration(caps: dict[str, Any], role: str) -> str:
    """caps-gate 探针登记名＝门清单 probes 文本内首个 caps-gate 探针段。

    登记缺席＝拒启（永不禁用默认放行）。
    """
    probes = seat_section(caps, role).get("probes")
    if not isinstance(probes, str) or not probes.strip():
        raise WorkerRefuseLaunch(f"[seat.{role}] probes key missing (probe registration)")
    m = re.search(r"caps-gate[^（）]*探针", probes)
    if not m:
        raise WorkerRefuseLaunch(
            f"[seat.{role}] probes text lacks a caps-gate probe registration"
        )
    return m.group(0)


def _tools_allow(sec: dict[str, Any]) -> list[str]:
    """api＋local_uses 登记面 → 会话工具白名单（确定性投影，可复演）。"""
    tools: list[str] = []
    for key in ("api", "local_uses"):
        for item in sec.get(key) or []:
            if isinstance(item, str):
                tools.append(item)
            elif isinstance(item, dict):
                tools.extend(str(k) for k in item)
    return tools


def _write_face(sec: dict[str, Any], role: str) -> list[dict[str, str]]:
    """artifacts workspace-write 登记面 → 会话写目标预授权集合。"""
    face = [
        {"name": str(item.get("name", "")), "path": str(item.get("path", ""))}
        for item in sec.get("artifacts") or []
        if isinstance(item, dict) and item.get("op") == "workspace-write"
    ]
    if not face:
        raise WorkerRefuseLaunch(f"[seat.{role}] no workspace-write artifacts registered")
    return face


def build_session_config(caps: dict[str, Any], role: str) -> dict[str, Any]:
    """会话级配置（预算/白名单/写目标/令牌四节）——键键对齐门清单。"""
    sec = seat_section(caps, role)
    budgets = sec.get("budgets")
    if not isinstance(budgets, dict) or not budgets:
        raise WorkerRefuseLaunch(f"[seat.{role}.budgets] missing from caps registry")
    auth = sec.get("authorization")
    if not isinstance(auth, dict) or not auth.get("token_scope"):
        raise WorkerRefuseLaunch(
            f"[seat.{role}.authorization] token_scope missing from caps registry"
        )
    return {
        "schema_version": SESSION_CONFIG_VERSION,
        "role": role,
        "registry_file": (caps.get("meta") or {}).get("registry_file"),
        "budgets": dict(budgets),
        "tools_allow": _tools_allow(sec),
        "write_face": _write_face(sec, role),
        "token_policy": {
            "source": auth["token_scope"],
            "session_zeroed": list(SESSION_ZEROED_TOKENS),
        },
        "probe_registration": probe_registration(caps, role),
    }


def session_config_json(caps: dict[str, Any], role: str) -> str:
    return json.dumps(build_session_config(caps, role), ensure_ascii=False, indent=2) + "\n"


def parse_session_config(text: str) -> dict[str, Any]:
    """会话配置解析（生成面复演/换入共用此校验——负对照同实现）。"""
    config = json.loads(text)
    if not isinstance(config, dict):
        raise ValueError("session config must be a JSON object")
    if config.get("schema_version") != SESSION_CONFIG_VERSION:
        raise ValueError("session config schema_version drift")
    missing = [k for k in _SESSION_CONFIG_REQUIRED if k not in config]
    if missing:
        raise ValueError(f"session config missing keys: {missing}")
    if not isinstance(config["budgets"], dict) or "droid_wall_sec" not in config["budgets"]:
        raise ValueError("session config budgets.droid_wall_sec missing")
    if not isinstance(config["write_face"], list) or not config["write_face"]:
        raise ValueError("session config write_face empty")
    if not config["token_policy"].get("session_zeroed"):
        raise ValueError("session config token_policy.session_zeroed empty")
    return config


def session_config_dir() -> Path:
    """生成物落位目录：FOREMAN_SESSION_DIR 注入目录优先，未注入回退 cwd。

    注入面（W-19）：目录缺席则创建（沙盒目录是包装器自身的合法写位）；
    回退面（存量 tmp_path 形态测试/旁路调用）保持 cwd 落点语义不变。
    """
    injected = os.environ.get(SESSION_DIR_ENV, "").strip()
    if injected:
        sandbox = Path(injected)
        sandbox.mkdir(parents=True, exist_ok=True)
        return sandbox.resolve()
    return Path.cwd()


def worker_preflight(caps_path: Path, role: str, prompt_file: Path) -> dict[str, Any]:
    """拒启门：门清单读＋配置生成＋落 session-config.json＋复演校验。

    任何环节失败＝WorkerRefuseLaunch（调用方落 exit 2，会话永不启动）；
    生成物自身的校验失败（键面漂移）同属拒启面。墙值有效性在本函数内前置
    校验（非法值拒启于任何落盘之前），build_droid_timeout_cmd 的校验退居
    第二道防线。
    """
    if not prompt_file.is_file():
        raise WorkerRefuseLaunch(f"prompt file missing: {prompt_file}")
    caps = load_caps(caps_path)
    # 墙值有效性校验必须在预检内、任何生成物落盘之前：非法值（"x"/0/-1/
    # true/1.5）在这里拒启＝真实入口单行 exit 2 且零 session-config 落盘；
    # build_droid_timeout_cmd 的同款校验只是第二道防线。
    seat_budget_wall_sec(caps, role)
    text = session_config_json(caps, role)
    try:
        config = parse_session_config(text)  # 生成物必须能被同一校验读回
    except ValueError as exc:
        raise WorkerRefuseLaunch(f"generated session config failed validation: {exc}") from None
    # 显式解析的绝对路径：落位目录由 session_config_dir() 单源解析（沙盒
    # 注入目录优先，未注入回退 cwd），裸相对路径按进程 cwd 落点漂移的形态
    # 在注入面消除（CI worker 步 cwd=checkout 根，落点=RUNNER_TEMP 沙盒，
    # 真树零生成物——W-19 根治面）。
    config_path = session_config_dir() / SESSION_CONFIG_NAME
    _worker_write(config_path, text)
    config["session_config_path"] = str(config_path)
    return config


def _registered_globs(write_face: list[dict[str, str]]) -> list[str]:
    """登记面 → 可机器匹配的路径形态。

    文件路径形登记（含 <pid> 占位段）转 glob；纯散文行（如 F-1 卡面 allowed
    集合说明）不产生 glob——该面由 commit 步 BASE_SHA 比对执法，不属于本
    扫描面。
    """
    globs: list[str] = []
    for entry in write_face:
        m = re.match(r"[\w./][\w./<>-]*", entry.get("path", ""))
        if not m:
            continue
        globs.append(re.sub(r"<[^>]+>", "*", m.group(0)))
    return globs


def _card_allowed_paths() -> list[str]:
    """卡面 allowed 集合（PROCESS_JSON.files）——F-1 载体的会话侧镜像。"""
    raw = os.environ.get("PROCESS_JSON")
    if not raw:
        return []
    try:
        proc = json.loads(raw)
    except json.JSONDecodeError:
        return []
    files = proc.get("files") if isinstance(proc, dict) else None
    if not isinstance(files, list):
        return []
    return [str(f) for f in files if isinstance(f, str) and f]


def detect_out_of_scope_writes(
    write_face: list[dict[str, str]],
    workspace: Path,
    *,
    t0: float,
    excluded: list[Path] | None = None,
) -> list[str]:
    """会话窗口内的越界写探查（判词 out-of-scope-write 的包装器机器面）。

    扫描边界＝工作区内 mtime 晚于会话启动的普通文件；包装器自身产物与
    VCS/工具缓存噪声排除；登记 glob 与卡面集合命中即放行。只读工作区。
    """
    globs = _registered_globs(write_face)
    excluded_resolved = {p.resolve() for p in (excluded or [])}
    # 包装器自身产物豁免（与写入点 session_config_dir 同源，两处一致）：
    # 生成物落位目录（沙盒注入面/回退 cwd）下的 session-config.json 在案
    # 即放行——扫描只覆盖工作区，注入面下该文件不在工作区，此豁免兜住
    # 回退 cwd 形态与调用方显式传入面。
    excluded_resolved.add((session_config_dir() / SESSION_CONFIG_NAME).resolve())
    card_paths = set(_card_allowed_paths())
    flagged: list[str] = []
    for path in sorted(workspace.rglob("*")):
        try:
            if not path.is_file() or path.is_symlink():
                continue
            if path.resolve() in excluded_resolved:
                continue
            rel = path.relative_to(workspace).as_posix()
            if path.stat().st_mtime < t0 - 1:
                continue
        except OSError:
            continue
        if rel.startswith(_SCAN_EXCLUDED_PREFIXES):
            continue
        if any(part in _SCAN_EXCLUDED_PARTS for part in path.parts):
            continue
        if rel == SESSION_CONFIG_NAME:  # 回退 cwd 形态的相对名豁免（与上同名绝对面双兜）
            continue
        if any(fnmatch.fnmatch(rel, g) for g in globs) or rel in card_paths:
            continue
        flagged.append(rel)
    return flagged

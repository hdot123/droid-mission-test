"""file:line 锚 token 文法（W-19 scrutiny R2 盲区封死）。

lock 自身正则（``team\\.yml:(\\d+)``／```:(\\d+)-(\\d+)` ``）只吞反引号
包裹的起点/区间，R2 实证 30 处 stale-but-ordered 锚正是据此漏网：
无反引号 slash 清单（``:1474/:1512``）整串不可见，区间 END 无判据。

本模块提供**独立于锁**的通用 token 文法：

- ``team.yml:A-B`` / ``path/file.py:A-B``（显式 host，单值或区间）；
- ```:N``/``:A-B``/``:N/:M/...``（裸 token，host 同行就近解析）；
- 不带反引号的 ``:N/:M`` slash 清单（R2 四大盲区之首）；
- 未能归类的 ``:N`` 样 token 单独计数（``UnclassifiedToken``），
  对账 dump 必须报告该计数——禁止用锁自己的正则生成 dump 自称「全覆盖」。

时间 frozen 审计报告（文件头声明审计基线 commit）不入对账面：
``FROZEN_AUDIT_MARKERS`` 命中时 skip 整文件（重指会篡改记录）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# 显式 host 锚：path/to/file:N / path/to/file:N-M（host 后紧跟冒号数字）
HOST_TOKEN_RE = re.compile(
    r"(?P<host>(?:[A-Za-z0-9_.\-/]+\.)?(?:ya?ml|md|py|toml|json|sh|txt))"
    r":(?P<start>\d+)(?:-(?P<end>\d+))?"
)
# 裸 token（反引号内或不含反引号的 slash 清单）：`:N`、`:N-M`、`:N/:M/:K`
# 负向 lookbehind 只排除数字/字母/点/横线（显式 host 尾与区间尾），**不排除
# 斜杠**——R2 实证：`:1474/:1512` 的第二项必须以 `/` 为前导被捕获。
# 已消费面由 iter_tokens 的 consumed 区间显式去重，不靠 lookbehind 猜。
BARE_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_.-]):(?P<start>\d+)(?:-(?P<end>\d+))?"
)
# 形式可疑、无法归类到具体 host 的残留冒号数字（供 `unclassified` 计数）。
SUSPICIOUS_RE = re.compile(r"(?<![\w./-]):(?=\d)")

FROZEN_AUDIT_MARKERS = (
    "审计基线",
    "审计基准",
    "baseline commit",
)

TEAM_HOSTS = ("team.yml", "team\\.yml")


@dataclass(frozen=True)
class AnchorToken:
    """单条 token：源文件/文档行/原文/宿主/起止行/是否显式 host。"""

    src: str
    docline: int
    raw: str
    host: str
    start: int
    end: int
    explicit: bool

    @property
    def is_team(self) -> bool:
        return self.host.endswith("team.yml")

    @property
    def lines(self) -> tuple[int, ...]:
        return (self.start,) if self.end == self.start else (self.start, self.end)

    @property
    def span(self) -> str:
        return f"{self.start}-{self.end}" if self.end != self.start else str(self.start)


@dataclass(frozen=True)
class UnclassifiedToken:
    src: str
    docline: int
    raw: str
    reason: str


def _nearest_host(line: str, before: int) -> str | None:
    """向左扫最近的**显式 team.yml 锚** host（其他文件裸锚不进 team 宇宙）。

    R2 实证：as-is:218 同一行既有 ``team.yml:1399`` 又有
    ``foreman_run_lib.py:45-48``；若在两者间取最近 host（foreman_run_lib.py）
    再把裸 ``:1480/:1518`` 判成非 team 锚，就会重演漏网。故只从左取
    最近的 team.yml 显式锚，且忽略其他宿主。
    """
    prefix = line[:before]
    matches = [m for m in HOST_TOKEN_RE.finditer(prefix) if m.group("host").endswith("team.yml")]
    return matches[-1].group("host") if matches else None


def _is_frozen(path: Path, lines: list[str]) -> bool:
    head = "\n".join(lines[:8])
    return any(m in head for m in FROZEN_AUDIT_MARKERS)


def iter_tokens(path: Path, src: str | None = None) -> tuple[list[AnchorToken], list[UnclassifiedToken]]:
    """逐文件扫描一行内全部显式锚/裸锚/slash 清单。

    返回 (tokens, unclassified)。unclassified 按“可疑冒号+数字但既不属于
    显式 host、也无同行 team.yml 宿主”计——即本工具**没看懂**的 token，
     dump 必须打印其计数，禁止假装零。
    """
    src = src or str(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    if _is_frozen(path, lines):
        return [], []
    tokens: list[AnchorToken] = []
    unclassified: list[UnclassifiedToken] = []
    for docline, line in enumerate(lines, 1):
        consumed: list[tuple[int, int]] = []
        for m in HOST_TOKEN_RE.finditer(line):
            raw = m.group(0)
            tokens.append(
                AnchorToken(
                    src=src,
                    docline=docline,
                    raw=raw,
                    host=m.group("host"),
                    start=int(m.group("start")),
                    end=int(m.group("end") or m.group("start")),
                    explicit=True,
                )
            )
            consumed.append(m.span())
        for m in BARE_TOKEN_RE.finditer(line):
            if any(m.start() >= s and m.start() < e for s, e in consumed):
                continue
            host = _nearest_host(line, m.start())
            if host is None:
                # 无宿主裸锚——可能引用别的文件的行；计未分类，不静默。
                unclassified.append(
                    UnclassifiedToken(src, docline, m.group(0), "no-team-host")
                )
                continue
            raw = m.group(0)
            tokens.append(
                AnchorToken(
                    src=src,
                    docline=docline,
                    raw=raw,
                    host=host,
                    start=int(m.group("start")),
                    end=int(m.group("end") or m.group("start")),
                    explicit=False,
                )
            )
            consumed.append(m.span())
    return tokens, unclassified


def iter_tree_tokens(root: Path, sources: tuple[str, ...]) -> tuple[list[AnchorToken], list[UnclassifiedToken]]:
    """按相对路径列表扫全树（调用方负责用 filesystem glob 保证非 ASCII 路径入面）。"""
    all_tokens: list[AnchorToken] = []
    all_unclassified: list[UnclassifiedToken] = []
    for src in sources:
        path = root / src
        if not path.exists():
            continue
        toks, uncl = iter_tokens(path, src)
        all_tokens.extend(toks)
        all_unclassified.extend(uncl)
    return all_tokens, all_unclassified

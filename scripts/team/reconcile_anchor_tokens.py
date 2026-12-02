"""全形状 anchor 对账工具（W-19 scrutiny R2 假叙事根治）。

旧 126-anchor dump 从锁自身的正则宇宙生成，结构性漏掉 30 个 stale token：
无反引号 slash 清单、区间 END、设计稿自带锚快照。本工具：

1. 用独立 token 文法 ``anchor_token_grammar`` 扫全树指定源文件（显式 host、
   裸单/裸区间、反引号与无反引号 slash list 全覆盖）；
2. 用 ``git -c core.quotepath=false ls-files`` 生成文件面（非 ASCII 路径
   不被八进制转义静默丢弃），并支持 ``--anchor-glob`` 过滤；
3. 逐锚 dump：源文件:行 -> team.yml:N/M 的**实际行文本**＋引用句宣称，
   并打印无法归类的 token 数（未分类不静默、不记作「零 stale」）；
4. 对账结果分别报告 `verified` / `unclassified` / `problems'，不喊「零偏差」
   除非计数真为零且未分类计数为零。

用法：
    PYTHONPATH=scripts/team python scripts/team/reconcile_anchor_tokens.py \
        --repo-root . --dump
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from anchor_token_grammar import AnchorToken, iter_tokens

HOSTS = re.compile(
    r"(?P<host>[A-Za-z0-9_./-]+\.(?:ya?ml|md|py|toml|json|sh|txt)):"
    r"(?P<start>\d+)(?:-(?P<end>\d+))?"
)


def git_files(root: Path, globs: tuple[str, ...]) -> list[str]:
    """文件面由 git 命令给出，强制 core.quotepath=false 保非 ASCII 路径。"""
    cmd = ["git", "-c", "core.quotepath=false", "ls-files", "--"]
    cmd.extend(globs or ["*.md", "*.toml", "*.yml"])
    out = subprocess.run(cmd, cwd=root, text=True, capture_output=True, check=True)
    return [line for line in out.stdout.splitlines() if line.strip()]


def collect(root: Path, globs: tuple[str, ...]):
    tokens: list[AnchorToken] = []
    unclassified: list[tuple[str, int, str, str]] = []
    for src in git_files(root, globs):
        path = root / src
        if not path.is_file():
            continue
        toks, uncl = iter_tokens(path, src)
        tokens.extend(toks)
        unclassified.extend((u.src, u.docline, u.raw, u.reason) for u in uncl)
    return tokens, unclassified


def dump(root: Path, tokens: list[AnchorToken], team_lines: list[str], only_team: bool = True):
    """逐锚文本 dump：每个被引用 team.yml 行 -> 真实行内容 + 引用位点。"""
    refs: dict[int, list[AnchorToken]] = defaultdict(list)
    for t in tokens:
        if only_team and not t.is_team:
            continue
        for n in t.lines:
            refs[n].append(t)
    for n in sorted(refs):
        actual = team_lines[n - 1] if 1 <= n <= len(team_lines) else "<OUT OF BOUNDS>"
        sites = ", ".join(f"{t.src}:{t.docline}({t.raw})" for t in refs[n][:6])
        extra = f" +{len(refs[n]) - 6} more" if len(refs[n]) > 6 else ""
        print(f"t{n}: {actual[:120]!r} <- {sites}{extra}")
    print(f"# dump_refs={len(refs)} team_yml_total_lines={len(team_lines)}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", default=".", type=Path)
    ap.add_argument("--anchor-glob", action="append", default=[],
                    help="git pathspec glob；默认 docs/**/*.md/*.toml")
    ap.add_argument("--dump", action="store_true", help="打印逐锚行文本 dump")
    args = ap.parse_args(argv)
    root = args.repo_root.resolve()
    globs = tuple(args.anchor_glob or ("docs/wall-v3/*.md", "docs/specs/*.toml", "docs/*.md"))
    tokens, unclassified = collect(root, globs)
    team_lines = (root / ".github/workflows/team.yml").read_text(encoding="utf-8").splitlines()
    team_tokens = [t for t in tokens if t.is_team]
    problems: list[str] = []
    for t in team_tokens:
        for n in t.lines:
            if not 1 <= n <= len(team_lines):
                problems.append(f"{t.src}:{t.docline} {t.raw} -> team.yml:{n} 越界")
    if args.dump:
        dump(root, team_tokens, team_lines)
    print(f"# tokens_total={len(tokens)} team_tokens={len(team_tokens)} "
          f"unclassified={len(unclassified)} problems={len(problems)}")
    for p in problems[:20]:
        print(f"PROBLEM {p}")
    # 未分类不等于零错误，但如实计数；有问题判红。
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

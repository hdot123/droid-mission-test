"""全 token 文法锁（W-19 scrutiny R2 四盲区收口）。

R2 实证：锁与 126-anchor dump 都只认反引号包裹的起点/区间，漏掉无反引号
slash 清单、区间 END 内容、以及非 ASCII 路径被 git 默认八进制转义丢弃。
本文件按真实文档行做正向样本，再用 copy + mutate 做真实负对照：
用 stale 值变异 RANGE_REFS 副本后，锁的**真判定函数**必须判红。
"""

from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "team"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import reconcile_anchor_tokens
import test_team_yml_anchor_lock as lock
from anchor_token_grammar import iter_tokens


def test_grammar_captures_unbackticked_slash_list():
    """R2 盲区 1：as-is:218 无反引号 `:1474/:1512` 必须进 token 面。"""
    toks, _unclassified = iter_tokens(
        REPO_ROOT / "docs/wall-v3/as-is-capability-inventory.md"
    )
    at218 = [t for t in toks if t.docline == 218 and t.is_team]
    # :1480/:1518（会话凭证 slash pair）＋双置空两区间
    assert any(t.start == 1480 and t.end == 1480 and not t.explicit for t in at218)
    assert any(t.start == 1518 and t.end == 1518 and not t.explicit for t in at218)
    assert any((t.start, t.end) == (1407, 1408) for t in at218)
    assert any((t.start, t.end) == (1519, 1520) for t in at218)


def test_grammar_captures_backtickless_credential_list_as_is_143():
    """R2 盲区 1 加剧：as-is:143 的 16 数清单全无反引号。"""
    toks, _unclassified = iter_tokens(
        REPO_ROOT / "docs/wall-v3/as-is-capability-inventory.md"
    )
    at143 = {t.start for t in toks if t.docline == 143 and t.is_team and not t.explicit}
    assert {1480, 1518, 1900, 1933, 2195, 2226, 2742, 2774, 3739, 3772, 4149, 4181} <= at143


def test_grammar_backtick_independent_design_232():
    """R2 盲区：设计稿:232 FACTORY_API_KEY 清单带反引号，BYOM 清单也是带反引号 slash list。"""
    toks, _unclassified = iter_tokens(
        REPO_ROOT / "docs/领班制-面墙API设计稿-v3.md"
    )
    at232 = {t.start for t in toks if t.docline == 232 and t.is_team}
    assert {157, 568, 1518, 1933, 2226, 2774, 3772, 4181} <= at232


def test_grammar_unclassified_token_count_is_reported():
    """dump 必须报告无法分类的 token 数（禁止声称零盲区却静默吞）。"""
    toks, _unclassified = iter_tokens(
        REPO_ROOT / "docs/wall-v3/as-is-capability-inventory.md"
    )
    # R2 实证该文件既有反引号裸锚也有无宿主裸锚；两类均须可数。
    assert any(t.explicit and t.is_team for t in toks)
    assert any(not t.explicit and t.is_team for t in toks)
    assert _unclassified and all(t.reason for t in _unclassified)


def test_range_end_has_content_criterion():
    """R2 盲区 2：区间 END 必须有内容判据（序与界合法但内容漂移仍须判红）。"""
    # 设计稿:428 修复后的两个区间：END 1408 = GH_TOKEN:""，END 2288 = r2_manifest。
    lines = lock.TEAM_YML.read_text(encoding="utf-8").splitlines()
    assert 'GH_TOKEN: ""' in lines[1408 - 1]
    assert "r2_manifest" in lines[2288 - 1]
    assert "Round-53 fix" in lines[2276 - 1]
    # 真判定函数：区间 END 内容必须匹配判据表。
    assert lock.range_end_content_ok(1407, 1408)
    assert lock.range_end_content_ok(2276, 2288)


def test_stale_end_mutation_is_red_on_real_detector():
    """真实负对照：对 RANGE_REFS 副本做 stale-END 变异，真判定函数必判红。

    取代旧的硬编码恒真式 ``assert 1407 <= 1402``。变异＝把 428 行的
    ``:2276-2288`` 尾端改成 R2 stale 的 ``:2270-2282``（序与界都合法），
    真检测器必须因 END 内容判据不符而判红。
    """
    mutated = copy.deepcopy(lock.RANGE_REFS)
    target = None
    for i, (src, dl, tok, a, b) in enumerate(mutated):
        if src.endswith("设计稿-v3.md") and dl == 428 and (a, b) == (2276, 2288):
            target = i
            break
    assert target is not None, "变异基线：设计稿:428 区间 :2276-2288 不在 RANGE_REFS"
    s, dl, _tok, a, b = mutated[target]
    mutated[target] = (s, dl, ":2270-2282", 2276, 2282)
    problems = lock.range_content_problems(mutated)
    assert any("2282" in p or "2270-2282" in p for p in problems), (
        f"stale-END 变异必须被真检测器判红，实际 problems={problems[:5]}"
    )


def test_frozen_audit_docs_are_excluded():
    """冻结审计报告（文件头声明基线 commit）不入重指宇宙。"""
    toks, _uncl = iter_tokens(
        REPO_ROOT / "docs/W-11-根治复查-只读审计报告.md"
    )
    assert toks == [], "冻结审计报告不得进 token 对账面（重指即篡改记录）"


def test_reconciliation_tool_sees_non_ascii_paths_and_reports_unclassified():
    """R2 盲区 3/4：git -c core.quotepath=false + 未分类计数 + dump 源于 token grammar。"""
    files = reconcile_anchor_tokens.git_files(
        REPO_ROOT, ("docs/wall-v3/*.md", "docs/specs/*.toml", "docs/*.md")
    )
    assert any("wall-v3" in f for f in files)
    assert any("面墙API设计稿" in f for f in files), (
        f"非 ASCII 设计稿路径被丢出文件面：{files[-6:]}"
    )
    out = subprocess.run(
        [sys.executable, "scripts/team/reconcile_anchor_tokens.py",
         "--repo-root", str(REPO_ROOT), "--anchor-glob", "docs/*.md", "--dump"],
        cwd=REPO_ROOT, text=True, capture_output=True,
        env={"PYTHONPATH": str(REPO_ROOT / "scripts" / "team"), "PATH": "/usr/bin:/bin"},
        check=False,
    )
    assert out.returncode == 0, out.stderr[-600:]
    assert "unclassified=" in out.stdout
    assert "设计稿-v3.md" in out.stdout
    # R2 五点位里被 stale 覆盖的目标行 dump 真实内容（非空文件行）。
    assert "t1407:" in out.stdout and 'GITHUB_TOKEN: \"\"' in out.stdout
    assert "t2288:" in out.stdout and "r2_manifest" in out.stdout

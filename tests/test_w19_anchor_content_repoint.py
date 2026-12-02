"""W-19 scrutiny R2 残留 stale 锚回归锁（零 stale 锚的内容判据面）。

round-1 的区间锁只查序与界，对 stale-but-ordered 锚全绿；本文件按引用位点
逐条登记「引用行宣称的内容」与被指 team.yml 行窗口判据（含区间 END），
把 30 处 R2 残留钉死。修法口径＝位置化设目标值（禁整行正则替换）。
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_LINES = (REPO_ROOT / ".github" / "workflows" / "team.yml").read_text(
    encoding="utf-8"
).splitlines()

# (源文件, 文档行, 被指 team.yml 行或区间, 宣称内容关键词)
# 五点位：A as-is:218 validate、B as-is:220 replan、C as-is:143 凭证、
# D 设计稿:232 FACTORY_API_KEY 清单、E 设计稿:428 设计契约自带锚快照。
R2_CONTENT_CLAIMS = [
    # A) as-is:218 validate 行：会话凭证 WORKER_CI_KEY/FACTORY_API_KEY、双置空
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1480, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1518, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1407, 'GITHUB_TOKEN: ""'),
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1408, 'GH_TOKEN: ""'),
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1519, 'GITHUB_TOKEN: ""'),
    ("docs/wall-v3/as-is-capability-inventory.md", 218, 1520, 'GH_TOKEN: ""'),
    # B) as-is:220 replan 行：FACTORY_API_KEY、零 token、落单 GH_TOKEN
    ("docs/wall-v3/as-is-capability-inventory.md", 220, 2226, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 220, 2227, 'GITHUB_TOKEN: ""'),
    ("docs/wall-v3/as-is-capability-inventory.md", 220, 2228, 'GH_TOKEN: ""'),
    ("docs/wall-v3/as-is-capability-inventory.md", 220, 2440, "GH_TOKEN"),
    # C) as-is:143 会话凭证 16 数（WORKER_CI_KEY/FACTORY_API_KEY 各 8）
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1480, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1518, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1900, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1933, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 2195, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 2226, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 2742, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 2774, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 3739, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 3772, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 4149, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 4181, "FACTORY_API_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1900, "WORKER_CI_KEY"),
    ("docs/wall-v3/as-is-capability-inventory.md", 143, 1933, "FACTORY_API_KEY"),
    # D) 设计稿:232 FACTORY_API_KEY 清单 8 数（与 out-of-graph 同清单对齐）
    ("docs/领班制-面墙API设计稿-v3.md", 232, 157, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 568, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 1518, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 1933, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 2226, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 2774, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 3772, "FACTORY_API_KEY"),
    ("docs/领班制-面墙API设计稿-v3.md", 232, 4181, "FACTORY_API_KEY"),
    # E) 设计稿:428 自带锚快照（validator 双置空、死因推断段两端）
    ("docs/领班制-面墙API设计稿-v3.md", 428, 1407, 'GITHUB_TOKEN: ""'),
    ("docs/领班制-面墙API设计稿-v3.md", 428, 1408, 'GH_TOKEN: ""'),
    ("docs/领班制-面墙API设计稿-v3.md", 428, 2276, "Round-53 fix"),
    ("docs/领班制-面墙API设计稿-v3.md", 428, 2288, "r2_manifest"),
]


@pytest.fixture(scope="module")
def docs() -> dict[str, list[str]]:
    cache: dict[str, list[str]] = {}
    for src, *_ in R2_CONTENT_CLAIMS:
        cache.setdefault(src, (REPO_ROOT / src).read_text(encoding="utf-8").splitlines())
    return cache


@pytest.mark.parametrize(
    "claim",
    R2_CONTENT_CLAIMS,
    ids=[f"{src.split('/')[-1]}:{dl}->t{n}" for src, dl, n, _ in R2_CONTENT_CLAIMS],
)
def test_r2_anchor_content_resolves(
    claim: tuple[str, int, int, str], docs: dict[str, list[str]]
):
    src, docline, n, needle = claim
    window = TEAM_LINES[n - 1 : n + 1]
    assert any(needle in ln for ln in window), (
        f"{src}:{docline} -> team.yml:{n} stale: {needle!r} not in "
        f"{TEAM_LINES[n - 1][:100]!r}"
    )


@pytest.mark.parametrize(
    "src,docline,tokens",
    [
        (
            "docs/wall-v3/as-is-capability-inventory.md",
            218,
            (":1480/:1518", ":1407-1408/:1519-1520"),
        ),
        (
            "docs/wall-v3/as-is-capability-inventory.md",
            220,
            (":2226", ":2227-2228", ":2440"),
        ),
        (
            "docs/领班制-面墙API设计稿-v3.md",
            232,
            (":157/:568/:1518/:1933/:2226/:2774/:3772/:4181",),
        ),
        (
            "docs/领班制-面墙API设计稿-v3.md",
            428,
            (":1407-1408", ":2276-2288"),
        ),
    ],
)
def test_r2_anchor_tokens_positional(
    src: str, docline: int, tokens: tuple[str, ...], docs: dict[str, list[str]]
):
    """被重指行必须出现新目标值；防止位置化设置遗漏或整行正则二次平移。"""
    line = docs[src][docline - 1]
    for token in tokens:
        assert token in line, f"{src}:{docline} 缺目标 token {token!r}"


def test_as_is_143_credential_list_all_correct(docs: dict[str, list[str]]):
    """凭证清单 16 数逐个正确：validate 1480/1518 等（12 处 R2 stale）。"""
    line = docs["docs/wall-v3/as-is-capability-inventory.md"][142]
    for stale in (":1474", ":1512", ":1894", ":1927", ":2220", ":2768", ":3727", ":3760", ":4137", ":4169"):
        assert stale not in line, f"as-is:143 仍有 stale 凭证锚 {stale}"
    for target in (":1480/:1518", ":2195/:2226", ":2742/:2774", ":3739/:3772", ":4149/:4181", ":1900/:1933"):
        assert target in line, f"as-is:143 缺目标凭证对 {target}"

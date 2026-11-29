"""team.yml 锚回归锁（round-5 收口）。

docs/wall-v3/*.md＋主设计稿＋foreman-caps.v1.toml 里的全部 ``team.yml:N``
显式锚与 ``:`N``` 裸锚逐条对 HEAD 解析（内容正则断言，形制照
test_wall_v3_design_contract.py 锚解析先例）：

- 每锚所在行必须落在 team.yml 行数范围内；
- 锚定行/窗口必须含逐锚登记的内容判据（文件/行号/关键词三元组）——
  行号漂移（team.yml 前后插入行）即红；
- 历史 by-design 锚显式白名单（``历史锚``语义标注同行在案）：指向 F3
  接线前树/设计稿写作时点的锚不做 HEAD 内容断言，只做行号范围检查。

数据源＝本文件的 ANCHOR_CONTENT 判据表（内容正则＋采样窗口）＋
HISTORICAL_ANCHORS 白名单（增删须同批改本测试——防锚清单单边漂移）。
不引 pyyaml：解析面与 lint 族同款文本切片。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_YML = REPO_ROOT / ".github" / "workflows" / "team.yml"

# 锚引用的源文件（新增锚须落进其中之一并同批登记判据）。
ANCHOR_SOURCES = (
    "docs/wall-v3/seat-gates.md",
    "docs/wall-v3/acceptance-line-map.md",
    "docs/wall-v3/as-is-capability-inventory.md",
    "docs/wall-v3/failure-specs.md",
    "docs/wall-v3/out-of-graph-artifacts.md",
    "docs/wall-v3/handoff-schemas.md",
    "docs/specs/foreman-caps.v1.toml",
    "docs/领班制-面墙API设计稿-v3.md",
)

# 显式锚 ``team.yml:N``；裸锚 ``:`N```（同行必须有宿主 team.yml 引用，解析时
# 归并到最近显式锚的宿主文件语境）。
EXPLICIT_ANCHOR_RE = re.compile(r"team\.yml:(\d+)")
BARE_ANCHOR_RE = re.compile(r"`:(\d+)`")

# 历史 by-design 锚（``历史锚``语义标注同行在案；指向 F3 接线前树/设计稿
# 写作时点，不做 HEAD 内容断言——round-4/5 逐处实读裁定留痕）。
# 键＝(行号集合的 frozenset 判据, 源文件)，值＝白名单理由。
HISTORICAL_LINE_NUMBERS: dict[int, str] = {
    599: "原裸跑行（main@7fe4c1f 裸形态；F3 后该号为包装器注释行）",
    2784: "原 worker2 裸跑行（F3 接线后移位）",
    851: "main@7fe4c1f 的 workers-wall-merge job 头行号（workers2 差异点历史句）",
    3029: "main@7fe4c1f 的 workers2-wall-merge job 头行号",
    4420: "main@7fe4c1f 的 pick_verdict_from_wall 调用行",
    4431: "main@7fe4c1f 的 PAT env 注入行",
    4448: "main@7fe4c1f 的 PR create 行",
    4659: "main@7fe4c1f 的 issue close/comment 面",
    4636: "main@7fe4c1f 的 assemble_chain_facts 调用行",
    4599: "main@7fe4c1f 的板面权威声明行",
    4389: "main@7fe4c1f 的 assemble job 头",
    4396: "main@7fe4c1f 的 assemble timeout 行",
    1779: "main@7fe4c1f 的 revalidate job 头",
    1806: "main@7fe4c1f 哨兵区段起（round-2 记法）",
    1816: "main@7fe4c1f 哨兵区段尾（round-2 记法）",
    3948: "main@7fe4c1f 的 validate2 adopt/flips 面",
    4338: "main@7fe4c1f 的 revalidate2 adopt 面",
    3107: "main@7fe4c1f 的 prep2 job 头",
    3618: "main@7fe4c1f 的 validate2 job 头",
    4010: "main@7fe4c1f 的 revalidate2 job 头",
    1784: "main@7fe4c1f 哨兵区段旧记（round-2 修正前的记法留痕）",
    1788: "main@7fe4c1f 哨兵区段旧记（round-2 修正前的记法留痕）",
}

# HEAD 内容判据表：行号 → 必含关键词（窗口采样——``window`` 行向下的内容
# 断言窗口，缺省 0＝锚行本体）。增删锚同批改这里（防锚清单单边漂移）。
# 形制照 tests/test_wall_v3_design_contract.py 的 anchors fixture。
# 空判据串 ("",)＝只做行号范围检查（空白/续行锚）。
ANCHOR_CONTENT: dict[int, tuple[str, ...]] = {
    3: ("Foreman pattern",),
    7: ("v2.7.0",),
    14: ("lead/foreman splits",),
    15: ("workers (one process card each",),
    18: ("soft timeout, single structured verdict",),
    21: ("assemble",),
    22: ("",),
    25: ("types: [created]",),
    30: ("",),
    31: ("permissions:",),
    33: ("issues: write",),
    37: ("env-check:",),
    44: ("issues: write",),
    45: ("actions: read",),
    46: ("./.github/workflows/env-check.yml",),
    52: ("lead:",),
    59: ("timeout-minutes: 15",),
    62: ("plan_issue_number",),
    75: ("",),
    79: ("GH_TOKEN",),
    86: ("comments = []",),
    117: ("Write BYOM settings",),
    120: ("WORKER_CI_KEY",),
    122: ("run_droid_session.py",),
    123: ("SESSION_NAME: team-lead",),
    131: ("headers = {",),
    133: ("x-ci-key",),
    134: ("x-opencode-session",),
    157: ("FACTORY_API_KEY",),
    195: ("valid JSON only",),
    202: ("run_droid_session.py",),
    203: ("--role lead",),
    214: ("lead-stream.jsonl",),
    215: ("attribution_mode",),
    217: ("",),
    218: ("# I8-B live only",),
    240: ("env:",),
    241: ("GH_TOKEN",),
    412: ("Post plan dispatch comment",),
    418: ("I8-B live only",),
    419: ("I8_LIVE_B_INVALID_GH_TOKEN",),
    429: ("API墙活验 B 评论硬失败",),
    430: ("export GH_TOKEN",),
    431: ("I8-B live fixture",),
    432: ("fi",),
    439: ("Upload plan artifact",),
    503: ("worker:",),
    508: ("timeout-minutes: 25",),
    529: ("Write BYOM settings (worker session)",),
    531: ("WORKER_CI_KEY",),
    534: ("SESSION_NAME: team-worker",),
    568: ("FACTORY_API_KEY",),
    599: ("worker. The wall budget comes from the caps registry",),
    605: ("run_droid_session.py",),
    710: ("else:",),
    712: ("PY",),
    720: ("GH_TOKEN",),
    722: ("RUN_ID",),
    731: ("git config user.name",),
    741: ("git reset --soft",),
    836: ("DROID_EXIT_CODE",),
    847: ("write_worker_delta.py",),
    860: ("overwrite: true",),
    862: ("workers-wall-merge:",),
    871: ("prep_should_run",),
    885: ("foreman-worker-delta-",),
    896: ("merge_worker_deltas.py",),
    936: ('print("prep_should_run:"',),
    944: ("foreman-run.json",),
    947: ("prep:",),
    1093: ('run(["git", "fetch", "origin"',),
    1104: ('merge = run(["git", "merge", "--no-ff"',),
    1226: ("Fail-closed: guard miss",),
    1234: ("worker_salvage",),
    1321: ("Upload evidence artifact",),
    1332: ("GH_TOKEN",),
    1382: ("wall_sync_job.py",),
    1393: ("validate:",),
    1398: ("timeout-minutes: 15",),
    1401: ('GITHUB_TOKEN: ""',),
    1466: ("",),
    1471: ("Write BYOM settings (validator session)",),
    1474: ("WORKER_CI_KEY",),
    1501: ("settings check | model:",),
    1503: ("x-ci-key present:",),
    1512: ("FACTORY_API_KEY",),
    1513: ('GITHUB_TOKEN: ""',),
    1514: ('GH_TOKEN: ""',),
    1526: ("build_validator_prompt",),
    1534: ("OVERRIDE_ARGS",),
    1535: ("fi",),
    1545: ("run_droid_session.py",),
    1721: ("foreman-run.json",),
    1732: ("run_adopt_step.py",),
    1790: ("revalidate:",),
    1817: ("Refuse a second revalidate",),
    1886: ("",),
    1891: ("Write BYOM settings (validator revalidate session)",),
    1894: ("WORKER_CI_KEY",),
    1916: ("x-ci-key",),
    1927: ("FACTORY_API_KEY",),
    1949: ("OVERRIDE_ARGS",),
    2141: ("upload-artifact@v4",),
    2152: ("replan:",),
    2154: ("needs: [lead, prep, validate, revalidate]",),
    2181: ("team-*-issue-",),
    2187: ("Write BYOM settings (replan session)",),
    2189: ("WORKER_CI_KEY",),
    2209: ("baseUrl",),
    2220: ("FACTORY_API_KEY",),
    2221: ('GITHUB_TOKEN: ""',),
    2222: ('GH_TOKEN: ""',),
    2259: ("attributed",),
    2270: ("# Round-53 fix",),
    2276: ("absent branch",),
    2278: ("branch not present",),
    2279: ("blocked_by_pid",),
    2282: ("r2_manifest",),
    2287: ("branch_present",),
    2289: ("the round-1 branch for process",),
    2405: ("replan-prompt.txt",),
    2406: ("attribution_mode",),
    2416: ("run_droid_session.py",),
    2420: ("--exit-out replan-droid-exit.txt",),
    2423: ("Upload replan droid stream",),
    2431: ("Validate plan v2 and file the revision",),
    2434: ("GH_TOKEN",),
    2649: ("GH_TOKEN",),
    2708: ("worker2:",),
    2728: ("Install dev dependencies",),
    2734: ("Write BYOM settings (worker round 2 session)",),
    2736: ("WORKER_CI_KEY",),
    2757: ("x-ci-key",),
    2768: ("FACTORY_API_KEY",),
    2801: ("run_droid_session.py",),
    3017: ("PROCESS_ID",),
    3060: ("merge_worker_deltas.py",),
    3077: ("merge_worker_deltas.py",),
    3107: ("Patch ForemanRun (prep2)",),
    3114: ("prep_should_run",),
    3129: ("prep2:",),
    3618: ("Patch ForemanRun (prep2)",),
    3640: ("validate2:",),
    3648: ('GITHUB_TOKEN: ""',),
    3649: ('GH_TOKEN: ""',),
    3702: ("Write BYOM settings (validator round 2 session)",),
    3724: ("Write BYOM settings (validator round 2 session)",),
    3727: ("WORKER_CI_KEY",),
    3738: ("x-ci-key",),
    3760: ("FACTORY_API_KEY",),
    3761: ('GITHUB_TOKEN: ""',),
    3762: ('GH_TOKEN: ""',),
    3771: ("run_droid_session.py",),
    3948: ("failed_processes",),
    3970: ("run_adopt_step.py",),
    4032: ("revalidate2:",),
    4040: ('GITHUB_TOKEN: ""',),
    4041: ('GH_TOKEN: ""',),
    4113: ("Write BYOM settings (validator revalidate round 2 session)",),
    4135: ("Write BYOM settings (validator revalidate round 2 session)",),
    4137: ("WORKER_CI_KEY",),
    4147: ("x-ci-key",),
    4169: ("FACTORY_API_KEY",),
    4170: ('GITHUB_TOKEN: ""',),
    4171: ('GH_TOKEN: ""',),
    4180: ("run_droid_session.py",),
    4338: ("failed_processes",),
    4360: ("run_adopt_step.py",),
    4396: ("",),
    4411: ("assemble:",),
    4418: ("timeout-minutes: 10",),
    4420: ("Checkout",),
    4423: ("",),
    4442: ("pick_verdict_from_wall.py",),
    4453: ("PROJECTS_STATE_PAT",),
    4463: ("project_state_write.py",),
    4529: ("gh pr create rc:",),
    4621: ("板面权威",),
    4626: ("post_comment_hard.py",),
    4658: ("assemble_chain_facts.py",),
}

# 主要判据缺失行＝空白/续行锚；其余行号经上表逐条实读填判据（2026-11-29）。
# 判据方向（round-3 收口，VAL-CI-001/锚锁质量）：判据＝引用句宣称的内容
# （引用句说「该行是什么」，判据就锁什么）——不是「该行当前恰好是什么」。
# 后者把错锚钉在错内容上恒绿（round-3 validator 实证 :1382 坏锚 531 全绿）。
# 判据复核面：test_anchor_criteria_match_citing_sentence 对被重锚行抽引
# 引用句关键词，判据与句子宣称错位即红。
def _iter_anchor_refs(text: str):
    """行号 → (显式 N 集, 裸 N 集) 逐行枚举。"""
    for lineno, line in enumerate(text.splitlines(), 1):
        explicit = [int(m.group(1)) for m in EXPLICIT_ANCHOR_RE.finditer(line)]
        bare = [int(m.group(1)) for m in BARE_ANCHOR_RE.finditer(line)]
        yield lineno, line, explicit, bare


@pytest.fixture(scope="module")
def team_lines() -> list[str]:
    return TEAM_YML.read_text(encoding="utf-8").splitlines()


def _all_refs() -> list[tuple[str, int, int]]:
    """全树锚引用清单（源文件, 文档行, team.yml 行号）。"""
    refs: list[tuple[str, int, int]] = []
    for src in ANCHOR_SOURCES:
        path = REPO_ROOT / src
        assert path.exists(), f"anchor source missing: {src}"
        text = path.read_text(encoding="utf-8")
        for lineno, line, explicit, bare in _iter_anchor_refs(text):
            if not explicit and not bare:
                continue
            # 裸锚必须与显式锚同行共现（宿主 team.yml 语境在案）；无宿主＝
            # 引用的是别的文件的裸锚（如 engine run_lead.sh ``:9-10``），不入表。
            if bare and not explicit:
                continue
            for n in explicit + bare:
                refs.append((src, lineno, n))
    return refs


ANCHOR_REFS = _all_refs()


class TestTeamYmlAnchorLock:
    """逐锚解析锁：全树 team.yml:N 引用对 HEAD 逐条断言。"""

    def test_anchor_universe_nonempty(self):
        assert len(ANCHOR_REFS) >= 250, (
            f"锚清单面塌缩（{len(ANCHOR_REFS)} 条）——源文件或正则面漂移"
        )

    def test_anchor_lines_in_range(self, team_lines: list[str]):
        for src, lineno, n in ANCHOR_REFS:
            assert 1 <= n <= len(team_lines), (
                f"{src}:{lineno} -> team.yml:{n} out of range ({len(team_lines)} lines)"
            )

    @pytest.mark.parametrize(
        "ref",
        [r for r in ANCHOR_REFS if r[2] in ANCHOR_CONTENT],
        ids=[f"{r[0].split('/')[-1]}:{r[1]}->t{r[2]}" for r in ANCHOR_REFS if r[2] in ANCHOR_CONTENT],
    )
    def test_anchor_content_resolves(self, ref: tuple[str, int, int], team_lines: list[str]):
        src, docline, n = ref
        needles = ANCHOR_CONTENT[n]
        window = team_lines[n - 1 : n + 3]
        assert any(needle in ln for needle in needles for ln in window), (
            f"{src}:{docline} -> team.yml:{n} content miss: expected one of "
            f"{needles!r}; got {team_lines[n - 1][:120]!r}"
        )

    def test_known_anchors_have_content_or_whitelist(self):
        """判据完备性锁：每个被引用行号要么有内容判据、要么在历史白名单。"""
        missing = {
            n for _, _, n in ANCHOR_REFS
            if n not in ANCHOR_CONTENT and n not in HISTORICAL_LINE_NUMBERS
        }
        assert not missing, (
            f"锚行号缺判据且不在历史白名单（增锚须同批补 ANCHOR_CONTENT 或"
            f" HISTORICAL_LINE_NUMBERS）：{sorted(missing)[:20]}"
        )

    def test_historical_whitelist_is_declared_in_prose(self):
        """白名单锚必须在散文里带「历史锚」语义标注（防白名单被滥用为新锚
        的静默放行通道——新锚要走内容判据，不走白名单）。"""
        for src in ANCHOR_SOURCES:
            path = REPO_ROOT / src
            text = path.read_text(encoding="utf-8")
            for lineno, line, explicit, _bare in _iter_anchor_refs(text):
                for n in explicit:
                    if n in HISTORICAL_LINE_NUMBERS:
                        assert "历史锚" in line, (
                            f"{src}:{lineno} 引用历史白名单行号 team.yml:{n} "
                            f"但同行缺「历史锚」语义标注"
                        )

    def test_removed_drift_anchors_absent(self):
        """round-2 实证漂移锚（4441/4463 错位）不得再以未标注形态出现。"""
        for src in ANCHOR_SOURCES:
            text = (REPO_ROOT / src).read_text(encoding="utf-8")
            for lineno, line, explicit, _bare in _iter_anchor_refs(text):
                for n in explicit:
                    assert n != 4441, (
                        f"{src}:{lineno} 仍引用 team.yml:4441（round-2 实证："
                        f"该号现为 fi 收尾行，写调用在 :4463）"
                    )


# 引用句宣称面（round-3 收口）：引用句 → 宣称关键词，按**引用位点**登记。
# round-3 validator 实证：判据若从被锚行现状自证（快照锁），坏锚与乱指锚
# 都恒绿——判据方向必须反过来：引用句说「该行是什么」，锚定行窗口就必须
# 真有什么。键＝(锚源文件, 引用行号)（位点驱动而非被指行号驱动——乱指锚
# ``team.yml:3`` 同样落在本执法面内；按被指行号登记会漏掉乱指形态）。
# 值＝引用句宣称该行必含的关键词（抽自引用句原文）。
CITING_CLAIMS: dict[tuple[str, int], tuple[str, ...]] = {
    ("docs/specs/foreman-caps.v1.toml", 220): ("reset --soft",),
    ("docs/specs/foreman-caps.v1.toml", 223): ("write_worker_delta.py",),
    ("docs/specs/foreman-caps.v1.toml", 225): ("merge_worker_deltas", "worker:",),
    ("docs/specs/foreman-caps.v1.toml", 230): ("GH_TOKEN", "WORKER_CI_KEY", "FACTORY_API_KEY"),
    ("docs/specs/foreman-caps.v1.toml", 251): ("prep:",),
    ("docs/specs/foreman-caps.v1.toml", 256): ('"merge", "--no-ff"',),
    ("docs/specs/foreman-caps.v1.toml", 260): ("prep_should_run", "merge_worker_deltas"),
    ("docs/specs/foreman-caps.v1.toml", 270): ("prep:",),
    ("docs/specs/foreman-caps.v1.toml", 275): ("GH_TOKEN",),
    ("docs/specs/foreman-caps.v1.toml", 289): ("validate:",),
    ("docs/specs/foreman-caps.v1.toml", 290): ("run_droid_session.py", "--role validator"),
    ("docs/specs/foreman-caps.v1.toml", 300): ("run_adopt_step.py",),
    ("docs/specs/foreman-caps.v1.toml", 309): ("validate:",),
    ("docs/specs/foreman-caps.v1.toml", 326): ("run_adopt_step.py",),
    ("docs/specs/foreman-caps.v1.toml", 339): ("replan:",),
    ("docs/specs/foreman-caps.v1.toml", 340): ("run_droid_session.py", "--role replan"),
    ("docs/specs/foreman-caps.v1.toml", 344): ("Validate plan v2",),
    ("docs/specs/foreman-caps.v1.toml", 356): ("replan:",),
    ("docs/wall-v3/as-is-capability-inventory.md", 117): ('GITHUB_TOKEN: ""',),
    ("docs/wall-v3/seat-gates.md", 697): ('GH_TOKEN: ""',),
}

# 引用句宣称面覆盖范围＝round-3 实证坏锚行族（TOML 全部 job 头/调用面锚＋
# 两 markdown 置空 env 锚）。扩面同批登记（判据完备性仍由
# test_known_anchors_have_content_or_whitelist 执法）。


class TestAnchorCriteriaQuality:
    """锚锁质量面（round-3 快照锁缺陷收口）：判据方向＝引用句宣称的内容。

    round-3 validator 实证：旧判据全部从被锚行现状提取——坏锚（:1382 指
    wall_sync_job.py 行却宣称 validate job）被钉在错内容上 531 全绿；把
    锚改指 :3（文件头，恰含别的内容判据关键词）同样全绿。缺陷根因＝判据
    自证。本族按**引用位点**收口（乱指锚 ``:3``/``:2708`` 同样落位——按
    被指行号登记会漏掉乱指形态）：
    - 逐位点执法：引用句宣称关键词必须真出现在被指行窗口（错锚即红）；
    - 判据表同向：ANCHOR_CONTENT 判据须与该位点宣称一致（两表背向漂移即红）；
    - 锁强度自证（错锚变异的判定面复演）。
    """

    @pytest.mark.parametrize(
        "ref",
        [r for r in ANCHOR_REFS if (r[0], r[1]) in CITING_CLAIMS],
        ids=[f"{r[0].split('/')[-1]}:{r[1]}->t{r[2]}" for r in ANCHOR_REFS if (r[0], r[1]) in CITING_CLAIMS],
    )
    def test_anchor_matches_citing_sentence_claim(self, ref: tuple[str, int, int], team_lines: list[str]):
        """引用句宣称执法：被指行窗口必须含引用句宣称关键词。

        错锚即红——round-3 复现形态（wrapper 锚乱指 :3/:2708、validate job
        头指 :1382）各窗口都不含本位点宣称，此断言抓红（旧快照锁对乱指
        形态恒绿：:3 的现状判据「Foreman pattern」从行现状自证）。
        """
        src, docline, n = ref
        needles = CITING_CLAIMS[(src, docline)]
        window = team_lines[n - 1 : n + 3]
        assert any(needle in ln for needle in needles for ln in window), (
            f"{src}:{docline} -> team.yml:{n} 引用句宣称 {needles!r} 不在该行窗口"
            f"（锚错位——round-3 快照锁缺陷形态；got {team_lines[n - 1][:120]!r}）"
        )

    @pytest.mark.parametrize(
        "n",
        sorted({r[2] for r in ANCHOR_REFS if (r[0], r[1]) in CITING_CLAIMS}),
        ids=[f"t{n}" for n in sorted({r[2] for r in ANCHOR_REFS if (r[0], r[1]) in CITING_CLAIMS})],
    )
    def test_content_criteria_agrees_with_citing_claim(self, n: int):
        """判据表同向锁：宣称位点的被指行号，其 ANCHOR_CONTENT 判据须与
        任一引用它的位点宣称同向（判据含宣称关键词之一）。"""
        claims = [
            kws for (src, _dl), kws in CITING_CLAIMS.items()
            if any(r[0] == src and r[2] == n for r in ANCHOR_REFS if (r[0], r[1]) in CITING_CLAIMS)
        ]
        criteria = ANCHOR_CONTENT.get(n)
        assert criteria is not None, (
            f"team.yml:{n} 被宣称面引用但 ANCHOR_CONTENT 缺判据（同批补）"
        )
        aligned = any(
            needle in criterion
            for kws in claims for needle in kws for criterion in criteria
        )
        assert aligned, (
            f"team.yml:{n} 的 ANCHOR_CONTENT 判据 {criteria!r} 与引用句宣称 "
            f"{claims!r} 错位（判据方向＝引用句宣称的内容，round-3 收口）"
        )

    def test_wrong_anchor_mutation_is_red(self):
        """锁强度自证（round-3 缺陷复现面）：锚错位必须可判红。

        round-3 实证形态：把 validate job 锚指到 worker2 job 头（:2708）或
        文件头（:3）时旧锁 531 全绿（判据从行现状自证）。新锁下两形态各自
        可判红：引用句宣称不在错锚窗口（判定面直接复演判定结果）。
        """
        import sys as _sys
        mod = _sys.modules[__name__]
        lines = mod.TEAM_YML.read_text(encoding="utf-8").splitlines()
        needles = CITING_CLAIMS[("docs/specs/foreman-caps.v1.toml", 290)]
        for wrong, note in ((2708, "worker2 job head"), (3, "file header")):
            window = lines[wrong - 1 : wrong + 3]
            assert not any(needle in ln for needle in needles for ln in window), (
                f"mutation precondition broken: {note} ({wrong}) must NOT carry the "
                f"validator wrapper claim {needles!r} — the wrong-anchor scenario "
                "is no longer reproducible; repoint this test"
            )
        # 对照正位：:1545 窗口必须命中宣称（判定面本身工作正常）。
        ok_window = lines[1544:1548]
        assert any("run_droid_session.py" in ln for ln in ok_window), (
            "control: the true anchor :1545 must resolve its claim"
        )

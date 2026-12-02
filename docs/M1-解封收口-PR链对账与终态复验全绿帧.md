# M1 解封收口：PR 链对账＋终态复验全绿帧（2026-12-02）

M1 三单（w19-sandbox-write／w20-env-payload／本收口单）现态对账与战场解封判定。全部数字当轮命令佐证，核验方法随文标注；本文件自洽可读。

---

## 一、PR 链对账（2026-12-02 `gh pr view/checks` 只读核验）

### 修复 PR（本 mission 产物，两单）

| PR | 内容 | 现态 | checks | 合并判定 |
|---|---|---|---|---|
| **#994** | W-19 写位沙盒化（head `06748f5a7b0084ebd1a9b64991127aeb63c2a0d3`，基线 main@`704e85a`） | OPEN，mergeable=MERGEABLE，mergeStateStatus=CLEAN | 2/2 SUCCESS（ci-ok＋foreman-run.v1 contract tests，run 46785407821） | **合并在途**：仓库无 auto-merge workflow 文件、PR 无 autoMergeRequest——按 PR 异步合并纪律不轮询不代合（零 `--admin`）；合并落地后回填 mergeCommit |
| **#995** | W-20 env 载荷根治（head `2e70176f3a32eb6fc29c3e9decc6333e914ca130`，同基线） | OPEN，mergeable=MERGEABLE，mergeStateStatus=CLEAN | 2/2 SUCCESS（run 46796667210） | 同上，**合并在途** |

文件面互斥核验（`gh pr diff --name-only` 当轮）：#994 与 #995 零交集（#995 仅 `.github/workflows/env-check.yml`＋`tests/test_env_check_gate_shell.py`）→ 合并顺序无关，零冲突面。

> 数字纪律注：A/D 两死窗口以 D 单 run 46281400209 实测为 **run 创建到 gate 判死 13 秒全链灭队**（job 执行窗口 11 秒）；mission 计划行文的「15 秒」为勘察期估算，以本表实测为准。全仓 13 秒实测口径统一见 W-20 立号登记（2026-12-02 scrutiny R1 返工，全篇 13 秒单口径）。
>
> W-20 体积账（同日返工，每数字单口种群单口径）：第 60 轮 4 支并发单项紧凑再序列化合计 **206,103B ＞ 131,072B**（第 4 支越线独立成立）；20-run 页整包 ~26.4KB/run（原始响应字节均值，scrutiny 期快照 505,817B，页随新 run 滚动）；页项紧凑均值 ~33.8KB（范围 ~15-52KB 随 commit message）。旧「505,817B ≈ ~32.4KB/run」为两口径混除，作废。详见 W-20 立号登记第一节②。

### 旧候选 PR 链（round-60 战役面，仅对账零触碰）

| PR | 身份 | 现态 |
|---|---|---|
| #992 | A 单（run 46281327537 产物，`team/issue-979/candidate-...-r2`） | OPEN，BLOCKED（checks 空，门步未跑/被清）；diff 零触及墙件（src/handoffs/status/tests 四文件当轮核验）——A 单 worker 两轮代码全对，纯死于 W-19 残渣误杀 |
| #993 | C 单（issue-981 候选） | OPEN，BLOCKED |
| #991 | D 单（issue-980 候选） | OPEN，BLOCKED（D 单 run 46281400209 死于 W-20，工单代码未及产出） |

main 现态：origin/main@`704e85a`（当轮 `git fetch`＋`git log origin/main -1` 核对），即两修复 PR 的共同基线，**尚无分叉提交**。

## 二、M1 终态复验（全绿帧，2026-12-02 当轮）

复验载体：本地集成分支＝`06748f5`＋`2e70176`（两修复 head 依序合并，零冲突，本地验证专用零推送）——因两 PR 分立尚未落地 main，全绿帧以合并现态取证；两 PR 文件互斥，合并后 main 的测试面即此现态。

| 门 | 命令（口径随 services.yaml/AGENTS.md） | 结果 |
|---|---|---|
| 全量 | `venv/bin/python -m pytest tests/ -q` | **1726 passed, 2 skipped in 52.88s**（exit 0） |
| 只增不减（形状集合） | `--collect-only` 基线（704e85a worktree）vs 集成树，去参数化 ID 逐对账 | 基线 735 shapes → 集成 747：**removed=0**，added=12（w19 复演族 6＋w20 复演族 6，全为新例）——行锚重指不改形状，假性掉数不存在 |
| CI 面 | `foreman-wall-ci.yml` pytest 步逐字复演 | **862 passed in 26.58s**（exit 0） |
| 五 lint | foreman／wall_exits／gh_project_parse／budgets／needs | 五个退出码全 0（"ok" 帧当轮各在案） |
| caps-gate | `check_seat_caps.py` | `caps-gate clean: full-tree seats=7`（exit 0） |
| W-19 复演 | `tests/test_worker_wrapper.py`＋`tests/test_env_check_gate_shell.py` 合跑 | **49 passed**（含真 cwd=repo 根＋注入沙盒零落盘、5×28KB 零 E2BIG＋负对照必红） |
| canary 语义变真 | `TestFamilyRegistry::test_samples_write_only_inside_tmp` 独立跑＋repo 根残渣检查 | **1 passed**（1.46s）；`session-config.json` 无此文件（清理后集树上零残渣） |
| 双 PR CI 帧 | `gh pr checks 994`／`gh pr checks 995` | 各 2/2 pass（帧当轮在案） |

基线对照：mission 锚「1728 passed+2 skipped」@`704e85a`——两修复 PR 的全量数（w19 支 1720+2／w20 支 1734+2）差异经形状集合对账全部归因于行锚重指（参数化 ID 平移）与新增复演例，removed shapes=0 成立；集成树 1726+2＝w19 面 1720＋w20 新增 6，与两 head 逐分吻合。

## 三、战场解封判定

**判定：解封前置条件以「两修复 PR 合并落地 main」为最后一步，现态＝合并在途。**

- 代码面/验证面：全绿（第二节全帧）——两缺陷根治均已落地且终态复验通过；
- 合并面：#994/#995 均 CLEAN＋全 checks 绿，走常规异步合并路径（零 `--admin`，不轮询），落地即完成；
- A/D 重派（战役面）：前置条件＝本判定＋大哥亲令。重派时点建议在两 PR 落地 main 之后——重派 run 的 env-check gate 步与 worker 会话步才会跑在根治后的形制上（现 main@704e85a 仍是带病形制，重派必再撞 W-19/W-20）。
- 若在合并落地前需要本判定的任何数字复核：本文件第二节命令均为幂等只读命令，可随时重放。

## 四、挂账（如实）

1. **两修复 PR 合并落地**（合并在途）——落地后 M1 状态升「全合」，mergeCommit 回填本文件与两立号登记。
2. **round-60 旧候选 PR 链处置**（#991/#992/#993 BLOCKED 在案）——属战役面收口，由重派决策一并裁定，不在本单范围。
3. **M2 防线三件**（同类清扫／同向锁／env 体积门／step-shell 复演范式条款）按双里程碑计划待 M1 全合后展开。

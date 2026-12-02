# W-19 立号登记：工人包装器写位 cwd 落点——60 轮 A 单「墙自撞」

日期：2026-12-02 ｜ 立号依据：第 60 轮总判不过（A/D 两死）三路勘察钉死，均非工单代码问题 ｜ 修复 PR：**#994**（head `06748f5a7b0084ebd1a9b64991127aeb63c2a0d3`，fix(w19) 单提交；基线 main@`704e85a`）。PR 现态（2026-12-02 `gh pr view/checks 994` 只读核验）：OPEN，checks 2/2 SUCCESS（ci-ok＋foreman-run.v1 contract tests，run 46785407821），mergeable=MERGEABLE，mergeStateStatus=CLEAN——**合并在途**（异步合并纪律，不轮询；合并落地后回填 mergeCommit）。

本报告自洽可读：所有行号与数字均当轮命令核验（基线 worktree@`704e85a`、PR diff `git show`、`gh api` run/job 日志），方法随文标注。

---

## 一、定义与病根（file:line）

**W-19 = worker 包装器生成物落点＝进程 cwd → CI worker 步在真树根落 `session-config.json` 残渣 → 必死 canary 对真树根断不存在 → 合法会话被自己启动时的合法残渣整体误杀。**

缺陷链（基线 main@`704e85a` 行号，`git show 704e85a:<path>` 核对）：

1. **写位交给 cwd**：`scripts/team/run_worker_session.py:223` `config_path = Path(SESSION_CONFIG_NAME).resolve()`（`SESSION_CONFIG_NAME = "session-config.json"` 定义于 `:35`）。落点＝进程 cwd；CI worker 步 cwd＝checkout 根 → 每次会话启动（`worker_preflight`）都在真树根写一份生成物。
2. **canary 断言面**：`tests/test_wall_v3_must_die.py:351`（`TestFamilyRegistry::test_samples_write_only_inside_tmp`）的 `:362-364` 断言 `not (REPO_ROOT / "session-config.json").exists()`（`REPO_ROOT`＝`:48`，repo 根）——「family must never write wrapper artifacts into the real tree」。
3. **三层同时缺位（根治对象是「缺位」不是残渣）**：
   - 设计层：设计契约（`docs/领班制-面墙API设计稿-v3.md`）零写位条款——生成物该落在哪从未被契约回答；
   - 实现层：落点被交给进程 cwd（`B3` 复现时代的旧注释还把它当「定死 cwd 漂移」的修复）；
   - 验证层：骨架批 15 断言全过＝**假绿**——验证面全在 pytest 调用面（测试先 `chdir(tmp_path)`，cwd 落点落在 tmp），生产执行面（CI step shell 真 cwd＝checkout 根）从未跑过；mission 契约里 `session-config` 零命中，无任何副作用断言。

## 二、60 轮归责（run/job 日志实证，`gh api` 当轮拉取）

| 对象 | 事实 | 证据 |
|---|---|---|
| A 单 run 46281327537 | 2026-11-29T15:58:04Z 创建（issue_comment 触发，head_branch=main），conclusion=**failure** | `gh api actions/runs/46281327537` |
| worker round-1 job 141404631191 | 16:00:27Z–16:04:44Z，**failure**：canary 红 | `gh api actions/jobs/141404631191/logs` |
| 死亡栈 | `tests/test_wall_v3_must_die.py:362` `AssertionError: family must never write wrapper artifacts into the real tree`，`exists = PosixPath('/home/runner/work/droid-mission-test/droid-mission-test') / 'session-config.json'` **exists→True** | 同上日志 ：1034–:1057 |
| worker round-2 job 141410462114 | 16:19:59Z–16:30:10Z，**success** | `gh api actions/runs/46281327537/jobs` |
| A 单代码面 | **两轮全对，零触及墙件**：PR #992（`team/issue-979/candidate-46281327537-r2`）diff 文件清单＝`src/algo_r60.py`、`team/handoffs/algo-r60.md`、`team/status/algo-r60.json`、`tests/test_algo_r60.py`（`gh pr diff 992 --name-only` 当轮核验）——workflows／scripts／canary 均不在内 | 同左 |

**归责结论**：worker 代码无责；死于骨架批包装器的合法会话启动副作用（写位 cwd 落点）×canary 对真树根的必死断言，属**基建缺陷**，修复责任在包装器与 CI 接线层（＝本单）。

## 三、修复内容（PR #994 实际 diff，`git show 06748f5` 核对；14 files，+691/−501）

| # | 修复 | 实际落点（修复后行号，当轮 `grep`/`sed` 核对） |
|---|---|---|
| 1 | **写位沙盒化（根治）** | `scripts/team/run_worker_session.py`：新增 `:40` `SESSION_DIR_ENV = "FOREMAN_SESSION_DIR"`；`:206` `session_config_dir()`——注入目录优先（缺席则建），未注入回退 cwd（存量 tmp_path 形态调用零改动照常绿）；`:244` `config_path = session_config_dir() / SESSION_CONFIG_NAME`；越界写扫描豁免（`:295-299` 一带）与写入点同源、与 `run_droid_session.py` excluded 参数两处一致 |
| 2 | **CI 接线** | `.github/workflows/team.yml`：worker/worker2 两会话步注入 `FOREMAN_SESSION_DIR=$RUNNER_TEMP` 派生沙盒目录；两处 commit 步 scratch 白名单加落位注释（条目保留＝回退面纵深防御）；接线由 `tests/test_team_yml_anchor_lock.py` 锁定 |
| 3 | **设计契约补条款** | 设计稿 §2.5 补「落位规范」：生成物落位＝会话沙盒目录，禁止落 repo 真树——写位首次入设计契约 |
| 4 | **锁面同批重锚** | team.yml 行锚重指同批完成：`tests/fixtures/wall-v3/design-contract.json`、`tests/test_team_yml_anchor_lock.py`、六件 `docs/wall-v3/*.md`＋设计稿＋`docs/specs/foreman-caps.v1.toml` 逐条实读重指（判词/键集零变更） |
| 5 | **执行面复演常驻** | `tests/test_worker_wrapper.py` 新增 `TestSessionDirSandbox`（`:615` 起，6 例）：注入目录收件且真 cwd＝repo 根零落盘、缺席自动建、canary 注入下独立绿、team.yml 两步接线锁、扫描豁免随真实落点、未注入回退 cwd 兼容 |

**canary 原样保留**：`test_wall_v3_must_die.py:362` 零改动——沙盒化后真树恒干净，断言语义变真（不再靠事后清理维持）。

## 四、验证账（2026-12-02 当轮，M1 终态复验帧，集成分支＝w19+w20 合并现态）

- canary 语义变真：`TestFamilyRegistry::test_samples_write_only_inside_tmp` 独立跑 **1 passed**（1.46s）；repo 根 `ls session-config.json` 无此文件。
- 执行面复演：`tests/test_worker_wrapper.py`（含 TestSessionDirSandbox 6 例）＋`tests/test_env_check_gate_shell.py` 合跑 **49 passed**。
- 全量：**1726 passed + 2 skipped in 52.88s**（基线 1728+2，只增不减判定＝形状集合对账：removed shapes=0，added=12＝两复演族 6+6 新例，零删改——对账脚本当轮输出）。
- CI 面：862 passed in 26.58s；五 lint 全绿退出码 0；caps-gate `seats=7`。
- PR #994 CI 帧：ci-ok pass＋contract tests pass（`gh pr checks 994` 当轮）。

## 五、边界登记

- PR #992 等 round-60 候选 PR 属战役面，A/D 重派由大哥亲令，本单零触碰。
- 回退 cwd 豁免面保留（存量 tmp_path 调用形态仍需）；注入面（CI）下豁免面为零——两处一致性由 `test_scanner_exemption_tracks_real_landing_spot` 锁定。

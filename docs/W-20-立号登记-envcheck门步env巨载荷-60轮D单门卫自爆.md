# W-20 立号登记：env-check gate 步 env 巨载荷——60 轮 D 单「门卫自爆」

日期：2026-12-02 ｜ 立号依据：第 60 轮总判不过（A/D 两死）三路勘察钉死，均非工单代码问题 ｜ 修复 PR：**#995**（head `2e70176f3a32eb6fc29c3e9decc6333e914ca130`，fix(w20) 单提交；基线 main@`704e85a`）。PR 现态（2026-12-02 `gh pr view/checks 995` 只读核验）：OPEN，checks 2/2 SUCCESS（ci-ok＋foreman-run.v1 contract tests，run 46796667210），mergeable=MERGEABLE，mergeStateStatus=CLEAN——**合并在途**（异步合并纪律，不轮询；合并落地后回填 mergeCommit）。

本报告自洽可读：所有行号与数字均当轮命令核验（基线 worktree@`704e85a`、`git show`、`gh api` 日志、真实 API 载荷实测），方法随文标注。

---

## 一、定义与病根（file:line）

**W-20 = env-check gate 步把在飞 team run 列表整包 JSON `export` 进环境变量 `RUNS_JSON`，下游只消费一个整数；每支在飞队伍贡献 ~28KB，第 4 支越线 Linux 单串上限（MAX_ARG_STRLEN 131,072B）后，同 step 内所有 exec 全炸，门卫自身 15 秒灭队。**

缺陷链（基线 main@`704e85a` 行号，worktree 实读核对）：

1. **env 巨载荷形制**：`.github/workflows/env-check.yml:214` `RUNS_JSON=$(gh api ".../runs?status=in_progress&per_page=20" ...)`；`:215` `export RUNS_JSON`；`:216` 下游 `json.loads(os.environ['RUNS_JSON']).get('total_count', 0)`——**只消费 total_count 一个整数**，却把整包 run 列表（含 head_commit 文件清单、两处 repository 镜像）搬进进程环境。
2. **per_page=20 放大器**：载荷上限随在飞 run 数线性增长；实测当轮 `gh api .../runs?per_page=20`（真实 GitHub 响应）20 run 计 505,817 字节，**~32.4KB/run**（head_commit 自身 ~38.8KB 量级、repository 双镜像 ~9.3KB/支）——4 支在飞即逼近/越线 131,072B。
3. **掩蔽**：`:216` 尾巴 `2>/dev/null || echo "?"`——python3 exec 同样死于 E2BIG（argv/env 越线对 exec 系统调用全面生效），首爆被静默降级为 WARN「在飞 run 数解析失败，未核查」，门步继续跑直到别处再爆。
4. **死亡形态**：同 step 后续所有 exec 全炸，死于 `cat "$RESULTS"`（渲染行 144＝yml 行 231 一带），exit 126。
5. **同形制无害存量**：`:134-135` 写 `API_JSON`（整包 export）/`:138` 读——固定 ~100B 量级，无害但同形制（同批收口）。
6. **引入与盲区**：`88ef8b8`（2026-11-17 09:36:35 +0800，env-check: reusable GitHub-side gate workflow）引入；引入时点早于全部 5 次修复 mission，全仓记录零命中——**纯盲区**：env 体积无门，step-shell 执行面无复演。

## 二、60 轮归责（run/job 日志实证，`gh api` 当轮拉取）

| 对象 | 事实 | 证据 |
|---|---|---|
| D 单 run 46281400209 | 2026-11-29T15:58:56Z 起，与 A 单（46281327537）同刻并发（issue_comment） | `gh api actions/jobs/141404200341` |
| env-check gate job 141404200341 | 15:58:56Z–15:59:07Z（**11 秒**），conclusion=**failure**，exit 126 | 同上＋日志 |
| 死亡栈 | `/home/runner/work/_temp/....sh: line 144: /usr/bin/cat: Argument list too long`＋`##[error]Process completed with exit code 126` | `gh api actions/jobs/141404200341/logs` :272-273 |
| 同日志掩蔽形制在案 | :241-243 逐字呈现旧形制：`RUNS_JSON=$(gh api ...per_page=20)`、`export RUNS_JSON`、`...2>/dev/null \|\| echo "?"` | 同上日志 |
| 灭队链 | gate 步先爆（15:59:07Z）→ worker 会话步无从运行：run 创建 15:58:54Z 起到 gate 判死共 **13 秒**全链灭队（job 执行窗口 11 秒），D 单工单代码未及产出、零责任 | run/jobs 时序（`gh api actions/runs/46281400209` created_at=15:58:54Z） |

**归责结论**：D 单工单代码无责；死于门卫 workflow 自身的 env 载荷形制，属**基建缺陷**，修复责任在 env-check.yml（＝本单）。

## 三、修复内容（PR #995 实际 diff，`git show 2e70176` 核对；2 files，+366/−8）

| # | 修复 | 实际落点（修复后行号，当轮 `sed` 核对） |
|---|---|---|
| 1 | **RUNS_JSON 出 env（通道根治）** | `env-check.yml:214` 改 `COUNT=$(gh api ".../runs?status=in_progress&per_page=1" --jq '.total_count' ...)`——`--jq` 由 gh 在本地过滤，巨 JSON 只过管道不进 env；`total_count` 与 per_page 无关，语义不变；per_page 20→1（载荷纵深防御）；`:215` 原位改 `if [ "$?" -eq 0 ]` 判定（等行数） |
| 2 | **API_JSON 文件通道（同批收口）** | `:135` `printf '%s' "$API_JSON" > api-permissions.json`；`:138` python3 改 `json.load(open("api-permissions.json"))`——JSON 零进 env |
| 3 | **掩蔽拆除** | `:216` 一带 `2>/dev/null \|\| echo "?"` 拆除：`--jq` 出错走既有 WARN 通道显形原始错误（runs-err.txt 前 300 字节）；COUNT 非整数新增 `add FAIL`＋`HARD_FAIL=1`（解析失败＝步失败显形，不再静默） |
| 4 | **行锚保全（等行数原地替换）** | 295 行不变；全部锚面（design-contract 测试＋`tests/fixtures/wall-v3/design-contract.json` 171-176/311-316＋`docs/specs/foreman-caps.v1.toml` 122-152）**零重锚零 stale**（当轮 `pytest tests/test_wall_v3_design_contract.py -q` 在 #995 全量绿帧内） |
| 5 | **执行面复演常驻（step-shell 级）** | 新增 `tests/test_env_check_gate_shell.py`（358 行，6 例）：fake gh 桩（PATH 注入）产 **5 支 ×≥28KB** run JSON 复演 gate 步真 shell，断言零 E2BIG、`cat` 正常、COUNT=5 正确、ok=true；**负对照**（旧形制整包 JSON 进 env）必红 exit 126＋掩蔽语义对照；非整数 COUNT 显形 FAIL |

## 四、验证账（2026-12-02 当轮，M1 终态复验帧，集成分支＝w19+w20 合并现态）

- 执行面复演：`tests/test_env_check_gate_shell.py`＋`tests/test_worker_wrapper.py` 合跑 **49 passed**（含 5×28KB 零 E2BIG 正演＋旧形制负对照必红）。
- 全量：**1726 passed + 2 skipped in 52.88s**（基线 1728+2，形状集合对账 removed=0、added=12，零删改）。
- CI 面 862 passed；五 lint 全绿退出码 0；caps-gate `seats=7`。
- PR #995 CI 帧：ci-ok pass＋contract tests pass（`gh pr checks 995` 当轮）。

## 五、边界登记

- 本单不含 lint 禁令（`export [A-Z_]*_?JSON` 判红）——env 体积门属 M2 防线（defense-lines）范围，挂账处已在 mission 计划明示。
- 真实 GitHub API 只读查询（当轮载荷实测）为 `gh api` 读面，零写面零 live 触发。

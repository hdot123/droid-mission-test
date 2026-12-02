# W-20 立号登记：env-check gate 步 env 巨载荷——60 轮 D 单「门卫自爆」

日期：2026-12-02 ｜ 立号依据：第 60 轮总判不过（A/D 两死）三路勘察钉死，均非工单代码问题 ｜ 修复 PR：**#995**（head `5632e624547f0c748d23230dbddcd45ab5798647`，fix(w20) 两提交——`2e70176` 根治＋`5632e62` scrutiny R1 追加的 errexit 安全捕获形制；基线 main@`704e85a`）。PR 现态（2026-12-02 `gh pr view/checks 995` 只读核验）：OPEN，checks 2/2 SUCCESS（ci-ok＋foreman-run.v1 contract tests，run 46820358894），mergeable=MERGEABLE，mergeStateStatus=CLEAN——**合并在途**（异步合并纪律，不轮询；合并落地后回填 mergeCommit）。

本报告自洽可读：所有行号与数字均当轮命令核验（基线 worktree@`704e85a`、`git show`、`gh api` 日志、真实 API 载荷实测），方法随文标注。体积账经 scrutiny R1 返工重写（同日追加）：**每个数字绑定唯口种群与单一量测口径**——旧稿把「20-run 页整包总量的页均」与「单项紧凑再序列化均值」两个口径混写为一个（整包÷页项数 ≠ 单项均值），两口径各自实测后分列，混写作废。

---

## 一、定义与病根（file:line）

**W-20 = env-check gate 步把在飞 team run 列表整包 JSON `export` 进环境变量 `RUNS_JSON`，下游只消费一个整数；在飞队伍第 4 支使载荷越线 Linux 单串上限（MAX_ARG_STRLEN 131,072B）后，同 step 内所有 exec 全炸，门卫自身灭队——run 创建到 gate 判死实测 13 秒。**

缺陷链（基线 main@`704e85a` 行号，worktree 实读核对）：

1. **env 巨载荷形制**：`.github/workflows/env-check.yml:214` `RUNS_JSON=$(gh api ".../runs?status=in_progress&per_page=20" ...)`；`:215` `export RUNS_JSON`；`:216` 下游 `json.loads(os.environ['RUNS_JSON']).get('total_count', 0)`——**只消费 total_count 一个整数**，却把整包 run 列表（含 head_commit 文件清单、两处 repository 镜像）搬进进程环境。
2. **per_page=20 放大器**：载荷上限随在飞 run 数线性增长。**体积账（2026-12-02 当轮实测，`gh api .../workflows/team.yml/runs?per_page=20`；每个数字单口种群单口径）**：
   - **① 第 60 轮 4 支并发（run 338-341）**：单项紧凑再序列化 51,522／51,527／51,525／51,529B，合计 **206,103B ＞ 131,072B**——D（341）为第 4 支，「第 4 支越线」独立成立，不依赖任何均值；
   - **② 20-run 页整包**：**528,287B ≈ ~26.4KB/run**（原始响应字节均值，单项 14,933-37,672B，随 commit message 长度 1,946-24,006B 增减）；scrutiny 期快照同命令 505,817B——列表页随新 run 滚动，快照不作锚，唯口径常在；
   - **③ 20-run 页项紧凑再序列化**：均值 **~33.8KB**（范围 ~15-52KB＝15,026-51,926B，随 commit message 增减）；scrutiny 快照同口径 ~31.9KB；
   - **④ 第 60 轮单项分解（紧凑口径）**：head_commit 38,813B（commit message 24,006B，中文 4,717 字转义膨胀 +9,434B）＋repository/head_repository 双镜像 4,509B×2；
   - 口径注：①③④为紧凑再序列化（`json.dumps(separators=(',',':'))`，中文转义膨胀），②为原始响应字节（`wc -c`）——**两口径不可互换相除**；旧「20 run 计 505,817 字节 ≈ ~32.4KB/run」为两口径混除（505,817÷20＝25,291B），作废；~28KB/run 为计划期保守估算（复演测试 `PER_RUN_FLOOR = 28 * 1024` 桩载荷下限沿用），当轮实测已取代之。
3. **掩蔽**：`:216` 尾巴 `2>/dev/null || echo "?"`——python3 exec 同样死于 E2BIG（argv/env 越线对 exec 系统调用全面生效），首爆被静默降级为 WARN「在飞 run 数解析失败，未核查」，门步继续跑直到别处再爆；D 单 gate job 日志 `:241-243` 三行逐字在案。
4. **死亡形态**：同 step 后续所有 exec 全炸，死于 `cat "$RESULTS"`（渲染行 144＝yml 行 231），exit 126；D 单 gate job（141404200341）日志 `:272-273` 逐字在案。
5. **同形制无害存量**：`:134-135` 写 `API_JSON`（整包 export）/`:138` heredoc 读环境变量——固定 ~100B 量级，无害但同形制（同批收口＝文件通道）。
6. **引入与盲区**：`88ef8b8`（2026-11-17 09:36:35 +0800，env-check: reusable GitHub-side gate workflow）引入；引入时点早于全部 5 次修复 mission，全仓记录零命中——**纯盲区**：env 体积无门，step-shell 执行面无复演。

## 二、60 轮归责（run/job 日志实证，`gh api` 当轮拉取）

| 对象 | 事实 | 证据 |
|---|---|---|
| D 单 run 46281400209 | 2026-11-29T15:58:54Z 创建（issue_comment），与 A 单（46281327537）同刻并发 | `gh api actions/runs/46281400209` |
| env-check gate job 141404200341 | 15:58:56Z–15:59:07Z（**11 秒**），conclusion=**failure**，exit 126 | 同上＋日志 |
| 死亡栈 | `/home/runner/work/_temp/....sh: line 144: /usr/bin/cat: Argument list too long`＋`##[error]Process completed with exit code 126` | `gh api actions/jobs/141404200341/logs` :272-273 |
| 同日志掩蔽形制在案 | :241-243 逐字呈现旧形制：`RUNS_JSON=$(gh api ...per_page=20)`、`export RUNS_JSON`、`...2>/dev/null \|\| echo "?"` | 同上日志 |
| 灭队链 | gate 步先爆（15:59:07Z）→ worker 会话步无从运行：run 创建 15:58:54Z 起到 gate 判死共 **13 秒**全链灭队（job 执行窗口 11 秒），D 单工单代码未及产出、零责任 | run/jobs 时序（`gh api actions/runs/46281400209` created_at=15:58:54Z） |

**归责结论**：D 单工单代码无责；死于门卫 workflow 自身的 env 载荷形制，属**基建缺陷**，修复责任在 env-check.yml（＝本单）。

## 三、修复内容（PR #995 实际 diff，`git diff 704e85a..5632e62` 核对；2 files，+453/−8，其中 env-check.yml 等行数 +8/−8）

| # | 修复 | 实际落点（修复后行号，当轮 `sed` 核对） |
|---|---|---|
| 1 | **RUNS_JSON 出 env（通道根治）** | `env-check.yml:214-215` 两行原位替换（等行数）为 `:214` 口径注释＋`:215` `if COUNT=$(gh api ".../runs?status=in_progress&per_page=1" --jq '.total_count' 2> runs-err.txt); then`——`--jq` 由 gh 在本地过滤，巨 JSON 只过管道不进 env；`total_count` 与 per_page 无关，语义不变；per_page 20→1（载荷纵深防御）；`if` 捕获形制使 gh 失败不被 `bash -e` 灭步（`5632e62` 追加；首提交 `2e70176` 的裸赋值形制下 else 分支不可达，scrutiny R1 返工） |
| 2 | **API_JSON 文件通道（同批收口）** | `:135` `printf '%s' "$API_JSON" > api-permissions.json`（JSON 零进 env）；`:138` python3 改 `json.load(open("api-permissions.json"))`——heredoc 内消费改读文件 |
| 3 | **掩蔽拆除＋失败显形** | `2>/dev/null \|\| echo "?"` 拆除：gh/`--jq` 失败走 `:225-226` WARN 显形 runs-err.txt 前 300 字节原始错误；COUNT 非整数 `:216-218` 新增 `add FAIL`＋`HARD_FAIL=1`（解析失败＝步失败显形，不再静默） |
| 4 | **行锚保全（等行数原地替换）** | 295 行不变；全部锚面（design-contract 测试＋`tests/fixtures/wall-v3/design-contract.json` 171-176/311-316＋`docs/specs/foreman-caps.v1.toml` 122-152）**零重锚零 stale**（当轮 `pytest tests/test_wall_v3_design_contract.py -q` 在 #995 全量绿帧内） |
| 5 | **执行面复演常驻（step-shell 级）** | 新增 `tests/test_env_check_gate_shell.py`（445 行，8 例，`--collect-only` 当轮）：fake gh 桩（PATH 注入）产 **5 支 ×≥28KB**（`PER_RUN_FLOOR = 28 * 1024`）run JSON 复演 gate 步真 shell（`bash --noprofile --norc -eo pipefail -c`），断言零 E2BIG、`cat` 正常、COUNT=5 正确、ok=true；**负对照**（旧形制整包 JSON 进 env）必红 exit 126＋掩蔽语义对照；非整数 COUNT 显形 FAIL；gh 失败复演例断言原始错误显形不被 `bash -e` 吞 |

## 四、验证账（2026-12-02 当轮，M1 终态复验帧，集成分支＝w19+w20 合并现态）

- 执行面复演：`tests/test_env_check_gate_shell.py`＋`tests/test_worker_wrapper.py` 合跑 **49 passed**（含 5×28KB 零 E2BIG 正演＋旧形制负对照必红）。
- 全量：**1726 passed + 2 skipped in 52.88s**（基线 1728+2，形状集合对账 removed=0、added=12，零删改）。
- CI 面 862 passed；五 lint 全绿退出码 0；caps-gate `seats=7`。
- PR #995 CI 帧：ci-ok pass＋contract tests pass（`gh pr checks 995` 当轮，run 46820358894）。

## 五、边界登记

- 本单不含 lint 禁令（`export [A-Z_]*_?JSON` 判红）——env 体积门属 M2 防线（defense-lines）范围，挂账处已在 mission 计划明示。
- 真实 GitHub API 只读查询（当轮载荷实测）为 `gh api` 读面，零写面零 live 触发。体积账复测量口径：整包字节＝HTTP 响应原始字节（`wc -c`）；单项字节＝列表 item 紧凑再序列化（`json.dumps(separators=(',',':'))`）——两口径不可互换相除，混写作废（scrutiny R1 返工点）。
- 本返工属 scrutiny R1 closeout 面追加（随 PR #996 追加 commit 落文档；已推提交的 commit 消息不可变，体积账镜像只在 PR body 层更新）：仅行文/口径修正，根治面与验证账零变更。

# SWEEP 同类清扫：全部 workflow `export` / `GITHUB_ENV` / `GITHUB_OUTPUT` 载荷审计表

日期：2026-12-03 ｜ 基线：main@`731b1b0`（M1 三 PR 已合） ｜ 审计方法：`rg -n 'export |GITHUB_ENV|GITHUB_OUTPUT|>>' .github/workflows/*.yml` 全量枚举 + 逐块读 heredoc 取值链 + 体积量级估算；与 `rg` 抽查对齐。

口径：`export` 为步内 shell-local（不跨步），`GITHUB_ENV` 跨步注入进程环境，`GITHUB_OUTPUT` 为步输出字符串（文件写入无 execve 上限，但 `fromJSON` → step `env:` 注入处受 Linux 单变量约 131,072B 上限约束）。判定三态：**有界无害**（标量/小文件通道）、**已修有界**（M1 W-20 已根治）、**登记理由**（潜在大载荷但保持有据，非未处置）。零未处置。

---

## 一、M1 W-20 修复复核（`env-check.yml`）

| # | file:line | 变量 / 通道 | 载荷与体积量级 | 判定 | 证据 / 保护 |
|---|---|---|---|---|---|
| 0a | `env-check.yml:134-135` `API_JSON` | 原 `export API_JSON=$(gh api .../permissions)` → 现写文件 `api-permissions.json`（`# W-20: JSON never enters env`）后 `json.load(open())` | 固定 ~200B，文件通道 | **已修有界** | `rg 'export.*JSON' env-check.yml` 零命中；PR #995 等行数替换，行锚未动 |
| 0b | `env-check.yml:215` `COUNT` | `COUNT=$(gh api ".../runs?status=in_progress&per_page=1" --jq '.total_count')` | 整数（~2B），`--jq` 本地过滤、巨 JSON 只过管道，`per_page=1` 纵深防御 | **已修有界** | W-20 复演测试 `tests/test_env_check_gate_shell.py::TestGateStepReplay` 5/5 + 负对照红；`2>/dev/null \|\| echo "?"` 掩蔽已拆（`:216` 一带） |

## 二、`export` 语句（全部）

| # | file:line | 变量 | 载荷与体积量级 | 判定 | 证据 / 保护 |
|---|---|---|---|---|---|
| 1 | `team.yml:430` | `GH_TOKEN=$I8_LIVE_B_INVALID_GH_TOKEN` | I8-B 夹具 PAT ~40B，shell-local，仅 ISSUE_TITLE 命中分支 | **有界无害** | 假凭证非真 token；零跨步 |
| 2 | `team.yml:1526/:1941/:3780/:4189` | `REPO_ROOT=${GITHUB_WORKSPACE}` | runner 路径 ~40B | **有界无害** | 同 heredoc 建 PYTHONPATH |
| 3 | `team.yml:1527/:1942/:3781/:4190` | `PYTHONPATH=${REPO_ROOT}/scripts/team` | ~50B | **有界无害** | 路径标量 |
| 4 | 其余 10 个 workflow（`droid.yml`/探针族/`foreman-wall-ci.yml` 等） | 无 `export` 命中 | 0 | **有界无害** | `rg '^ *export ' .github/workflows/` 全集仅上述 |

## 三、`GITHUB_ENV` 写入（跨步变量）

| # | file:line | 变量 | 载荷与体积量级 | 判定 | 证据 / 保护 |
|---|---|---|---|---|---|
| 5 | `team.yml:521`、`:2732` | `BASE_SHA=$(git rev-parse HEAD)` | 40-hex SHA，行 ~49B | **有界无害** | git 标量，不入 JSON |
| 6 | `team.yml:1542-1548`、`:1957-1963`、`:3796-3802`、`:4205-4211` | `VALIDATOR_DROID_WALL_SEC`、`ADOPT_RESERVE_SEC` | heredoc 打印 `KEY=int` 两行，值 480/120，~60B 合计 | **有界无害** | `budget_resolve.py::assert_validator_job_budget`（:82-88）钉死整数；每 job 覆写同两键，不累加 |

## 四、`GITHUB_OUTPUT` / 步输出（全量）

| # | file:line | 变量 / 通道 | 载荷与体积量级 | 判定 | 证据 / 保护 |
|---|---|---|---|---|---|
| 7 | `team.yml:108`、`repro-needs-chain.yml:15` | `duplicate` / `duplicate=false` | 布尔 ~20B | **有界无害** | 字面量 |
| 8 | `team.yml:392` | `processes=` `json.dumps(processes, ensure_ascii=False)`，1-6 张卡（`:267` 上限）；消费 `:513 fromJSON(needs.lead.outputs.processes)`→matrix，再注入 `PROCESS_JSON` 于 `:569/:641/:729` | 单卡实测 2.5-4.5KB；`task` 逐字转抄工单验收标准（lead prompt `:196`），文本无机器上限；`toJSON` 对 CJK `\uXXXX` 可 ~6× | **登记理由**（见 §五-1） | job output 是文件写入，直接字节无 execve 上限；放大链在 `:513→:569/:641/:729`，详见 §五 |
| 9 | `team.yml:2632` | `processes2=`，round-2 同形（含 `retry_note`）；消费 `:2724 fromJSON`→matrix，注入 `:2775/:2843/:2931` | 同 #8 | **登记理由**（见 §五-1） | 同上 |
| 10 | `team.yml:615`、`:2817` | `exit_code=${DROID_EXIT:-0}` | ~12B 整数 | **有界无害** | shell 标量 |
| 11 | `team.yml:940/:3129` | `prep_should_run` | 布尔 ~24B | **有界无害** | 布尔 |
| 12 | `team.yml:1299/:3551` | `candidate_branch` + `manifest_sha256` | 分支 ~40-60B + 64-hex | **有界无害** | SHA 定长 |
| 13 | `team.yml:1469/:3727` | `judgeable=json.dumps(list)` | ≤6 短 id，≤~100B；同时镜像到文件 `work/judgeable.json` | **有界无害** | id 受正则限定（^[a-z0-9][a-z0-9-]*$） |
| 14 | `team.yml:1716/:2085` | `overall` / `failed_processes` / `unattributed_failure` | 4B + ≤6 id + 布尔，~80B | **有界无害** | 同 #13 计数上限 |
| 15 | `team.yml:1740/:2109/:3984/:4374`（`run_adopt_step.py --github-output`）、`:3958-3960/:4348-4350`（内联合并） | `overall` / `failed_processes` / `unattributed_failure` / `flips` | 前三项 ~80B；`flips` ≤6 条 × 模型写的理由散文（无单条长度上限），job output 文件通道 | **有界无害**（flips 低危入账） | 条数 ≤工序数 6（`:267`）；不进 step `env:`，无需 execve 注入；散文仅落文件与下游结论分支 |
| 16 | `team.yml:1749/:1756/:2118/:2125/:4003/:4390` | `should_replan` / `should_revalidate` / `validate_job_conclusion` 等 | 布尔 + 短枚举字符串，~50B | **有界无害** | `compute_replan_gate.py` / `compute_validate_conclusion.py` 固定输出键 |
| 17 | `team.yml:4460` | `overall` / `candidate` / `picked_round` / `verdict_source`（`pick_verdict_from_wall.py`） | 4 标量，~120B | **有界无害** | 固定四行输出 |
| 18 | `team.yml:4597` | `pr_failed` | 布尔 ~20B | **有界无害** | 字面量 |
| 19 | `env-check.yml:229` | `ok=$([ "$HARD_FAIL" -eq 0 ] && echo true \|\| echo false)` | 布尔 ~12B | **有界无害** | 标量 |
| 20 | `env-check.yml:249`（`env_check_wall.py --github-output "$GITHUB_OUTPUT"`） | `foreman_ok` / `hard_fail_count` | 布尔 + 整数，~50B；墙 JSON 自走文件 `foreman-run.json` + artifact | **有界无害** | 脚本输出两标量行 |
| 21 | `i8-zero-escape-live-orchestrator.yml:49/:59`、`:89/:177/:251/:340`、`:113/:195/:269/:358` | `scene`（5 选枚举 ~9B / basename ≤30B）、`number`（issue 号 ~12B）、`run_id`（`gh run list --jq` 首项 databaseId ~12B） | 全为枚举/整数标量 | **有界无害** | `run_id` 经 `--jq` 投影，非整包 |
| 22 | `i8-zero-escape-live-c-fixture.yml:52` | `foreman_ok` / `hard_fail_count` | 同 #20 | **有界无害** | `\|\| true` 仅夹具 |

## 五、`$RESULTS` 文件通道（非 env，列入完整性）

| # | file:line | 通道 | 载荷与体积量级 | 判定 | 证据 / 保护 |
|---|---|---|---|---|---|
| 23 | `env-check.yml:88-90`（`: >` 截断后 `>> "$RESULTS"`）、`:112-126/:136-148/:156-161/:166-179`（python heredoc `>> "$RESULTS"`） | 文件 `env-check-results.tsv` | 每 PASS/FAIL/WARN 行 ≤~300B（`:151/:182/:199/:209/:225` 用 `head -c 300` 截错误行），~15-30 行 → 数 KB，纯文件 | **有界无害** | `:231 cat "$RESULTS"` 仅日志输出；JSON 明细（issue.json 等）走独立文件 |

## 五（续）、须改项评估与清零论证

**§五-1 `processes=`/`processes2=` → `PROCESS_JSON` 登记理由（唯一潜在大载荷面）**

1. 事实：卡数被 `team.yml:267` 限为 1-6，但 `task` / `scope` / `retry_note` 文本无机器上限；lead prompt `:196` 要求逐字转抄工单验收条目。GitHub `toJSON` 对中文走 `\uXXXX`（~6×），Linux 单 env 变量上限 MAX_ARG_STRLEN≈131,072B：一张极端卡越线会使该 worker job 的 execve 以 126 失败。**这是 fail-loud 而非静默截断**，与 W-20 的 `RUNS_JSON` 随在飞队数线性增长同型但触发条件不同（工单正文异常巨大，非并发）。
2. 实测余量：以仓内真实夹具卡（`tests/fixtures/v3-gate-rerun/a-work/plan.json` 等最大卡）模拟 `fromJSON→toJSON` 往返，单卡 env 2.5-4.5KB，距阈值约 28-50× 余量；`processes=` 本身写 `$GITHUB_OUTPUT` 文件，无 execve 上限。
3. 不在此单改的原因（逐条登记，非「未处置」）：
   - 写端改 `ensure_ascii=True` 属**可证伪的无效改动**：`fromJSON`（`:513/:2724`）先解析成对象、抹掉源编码，`toJSON` 重新序列化；用仓内夹具实测两种 ensure_ascii 源串经 `json.loads→json.dumps(ensure_ascii=True)` 得**逐字节相同**的 3441B。
   - 在写端截断 `task`/`scope`/`retry_note` 会**静默弱化 worker 可见的卡面文本**（验收条目是卡的唯一工作指令），违反「判词只增不改 / 不弱化」；E2BIG 是响亮失败，截断是隐形丢内容，后者更危险。
   - 真根治（`task_ref` 指向 plan 工件 + worker 步下载工件 + fail-closed 读取全文）需新增 worker 下载步、改 token scope 声明、重锚 65+ 行锚面，超出本单「等行数/最小 diff」边界；登记为独立合同迁移路径。
4. 全文无丢失通道：`team.yml:357/:370/:2601` 的子issue 正文含完整 task，`team-plan.json`/`team-plan-v2.json` 工件上传（`:439-443/:2707-2710`），replan 下载面 `stage/plan-v1.json`（`:2213`）亦有全文；一旦迁移需保持这三条中的至少一条 fail-closed 可读。

**清零结论**：M1 两处大 JSON 进 env 已修（#0a/#0b，零 `export.*JSON` 命中）；其余 22 行均为定长/枚举/布尔/有界列表或纯文件通道；唯一潜在大载荷面 #8/#9 已按上文三条**登记理由**并给出阈值、实测余量与升级路径。无「须改但未处置」项。

抽查命令（当轮实测）：`rg -n 'export |GITHUB_ENV|GITHUB_OUTPUT|>> *"\$GITHUB' .github/workflows/` —— 命中集合与本文 §二-§四逐行对齐；`rg -n 'export .*JSON' .github/workflows/` 零命中。

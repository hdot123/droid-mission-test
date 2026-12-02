# SWEEP 同类清扫：scripts/team/ 相对路径 / cwd 依赖写面审计表

日期：2026-12-03 ｜ 基线：main@`731b1b0`（M1 三 PR 已合） ｜ 本单修复 PR 见文末回填 ｜ 审计方法：`rg` 全量枚举 `open(...,"w"/"a")`、`write_text/write_bytes/mkdir/touch/shutil`、裸 `Path(...)` + 逐点读源码触发链与 CI cwd 语境；与爆炸面抽查对齐。

本报告自洽可读：每一写点均列 file:line、触发条件、落位判定与处置；处置只有三态——**修**（本单落地代码整改）、**已修**（M1 既修）、**登记理由**（有意落位，附契约依据，非未处置项）。零未处置。

---

## 一、CI cwd 语境（判定基准）

- worker / worker2 会话步 cwd＝checkout 根；`FOREMAN_SESSION_DIR="$RUNNER_TEMP/foreman-session-worker"` 注入于 `team.yml:608` / `:2810`（W-19 已修）。
- validator 四步（validate / revalidate / validate2 / revalidate2）以 `working-directory: work` 运行（`team.yml:1523` / `:1938` / `:3777` / `:4186`），产物落 `work/`。
- lead / replan / adopt / prep / assemble 等步无 `working-directory`，cwd＝checkout 根；`--wall foreman-run.json`、`--out verdict.json` 等相对参数以该根为落位——此根即artifact上传根，是有意契约面。

## 二、审计表

### A 类：cwd 依赖裸写（W-19 同类形）——本单修复

| # | file:line | 写点 / 表达式 | 触发条件 | 落位判定 | 处置 | 理由 / 证据 |
|---|---|---|---|---|---|---|
| A1 | `adopt_verdict.py:230`→`(verdict_artifact_dir()/"verdict.json").write_text`（原 `Path("verdict.json")`） | 采认失败回收分支 `_recover_salvage()` 写 verdict.json | adopt 步（validate/revalidate/validate2/revalidate2 四支，`team.yml:1738/:2107/:3982/:4372`）；原落点＝cwd | 原：cwd 无参裸写（W-16 24/24 worker 全灭同形）；修后：`FOREMAN_VERDICT_DIR` 注入优先，未注入回退 cwd | **修** | 新单源 `foreman_run_lib.py::verdict_artifact_dir()`；CI 不注入理由见 §三-1 |
| A2 | `adopt_verdict.py:251`→`（同上 /"verdict.md")`（原 `Path("verdict.md")`） | `_recover_salvage()` 写 verdict.md | 同 A1 | 同 A1 | **修** | 同 A1 |
| A3 | `adopt_verdict.py:466`→`（同上 /"verdict.json")` | 正常判定分支写 verdict.json | 同 A1 | 同 A1 | **修** | 同 A1 |
| A4 | `adopt_verdict.py:494`→`（同上 /"verdict.md")` | 正常判定分支写 verdict.md | 同 A1 | 同 A1 | **修** | 同 A1 |
| A5 | `adopt_verdict.py:519`→`（同上 /"verdict.json")` | 异常兜底分支写 verdict.json | 同 A1 | 同 A1 | **修** | 同 A1 |
| A6 | `adopt_verdict.py:522`→`（同上 /"verdict.md")` | 异常兜底分支写 verdict.md | 同 A1 | 同 A1 | **修** | 同 A1 |
| A7 | `adopt_verdict.py:501/:508/:526`（`Path("verdict.json").exists()`）→`（verdict_artifact_dir()/"verdict.json").exists()` | 完整性/采认判定读侧 | 同 A1 | 必须与写侧同源，否则注入下采认必假失败 | **修** | 与 A1-A6 同批同向改动 |
| A8 | `run_adopt_step.py:66`→`verdict_artifact_dir() / "verdict.json"` | 读 verdict.json 产 `$GITHUB_OUTPUT`（overall/failed_processes/flips） | 同 A1（`--github-output`） | 读侧同源；子进程继承 `FOREMAN_VERDICT_DIR` | **修** | 与 A1-A7 同一解析函数 |
| A9 | `run_worker_session.py:215-245`（`session_config_dir() / "session-config.json"`） | worker_preflight 写 session-config.json | CI worker/worker2 步（`team.yml:608/:2810`） | 落 `$RUNNER_TEMP` 沙盒；未注入回退 cwd | **已修（W-19）** | canary `tests/test_wall_v3_must_die.py:362` 原样保留，语义变真；复演 `tests/test_worker_wrapper.py::TestSessionDirSandbox` |

### B 类：有参 / 模块常量的相对写面——登记理由（有意落位，非未处置）

| # | file:line | 写点 / 表达式 | 触发条件 | 落位判定 | 处置 | 理由 / 证据 |
|---|---|---|---|---|---|---|
| B1 | `adopt_verdict.py:338` | `draft_path = work_dir / "verdict-droid.json"`；`--work-dir` 默认 `"work"` | I-6 机器组装草稿 | `<cwd>/work/verdict-droid.json` | **登记理由** | 与 workflow 同批写 `work/verdict-droid.json`（`team.yml:1596/:2000/:3848/:4248`）及上传路径一致；移动需改 4 支 heredoc + 上传 + 墙键 |
| B2 | `write_worker_delta.py:165` | `Path(args.out).write_text`，`--out` 默认 `worker-delta.json` | worker 步 `team.yml:853/:3051` | checkout 根 worker-delta.json | **登记理由** | 上传步同路径取件；`tests/test_verify_marker_interaction.py` 以 cwd=ws 执行真步 shell 锁定 |
| B3 | `run_droid_session.py:254/:304/:367-368` | `--stream-out` / `--exit-out` 派生 mkdir+写 | lead/worker/validator droid 会话步 | `--stream-out` 与 `--exit-out` 参数给定；lead/worker 落 checkout 根，validator 落 `work/` | **登记理由** | 显式 CLI 参数驱动（非裸写），路径即各步产物根；既有测试传绝对 tmp 路径 |
| B4 | `lead_plan_segments.py:155` | `plan_path.write_text(plan_path=None→PLAN_PATH=Path("team-plan.json") :22)` | lead 步 stitch/assert-ready（`team.yml:227/:235/:250`） | checkout 根 team-plan.json | **登记理由** | 单源拼接契约；上传 `team-plan.json`（`team.yml:439-443`）；`tests/test_lead_plan_segments_b2.py` 等覆盖 |
| B5 | `salvage_verdict.py:130` | `work_dir / "verdict-partial.json"`，CLI `--work-dir` 默认 `"."` | validator 会话内 `--work-dir .`（prompt template SESSION DISCIPLINE） | 会话自身目录（CI 中＝`work/`） | **登记理由** | `"."` 是会话相对语义而非 checkout 根；上传 `work/verdict-partial.json` |
| B6 | `worker_salvage.py:518/:540/:597` | `evidence_dir / packs/<pid>/{status,handoff}.json` / `evidence_dir/manifest.json` | prep 步 heredoc `salvage_packs(evidence_dir="evidence", ...)`（`team.yml:1243/:3496`） | checkout 根 `evidence/` 树 | **登记理由** | 证据树按 manifest sha256 校验并打 `evidence.tar.gz`；测试传绝对 tmp 目录 |
| B7 | `pick_verdict_from_wall.py:133` | `Path(args.out)`，`--out` 默认 `final-verdict.json` | assemble 步 `team.yml:4454 --out final-verdict.json` | checkout 根 final-verdict.json | **登记理由** | 参数驱动，收口步同 cwd 消费 |
| B8 | `check_summary.py:59` | `evidence_dir / check-summary.json`，`--evidence-dir` 默认 `"evidence"` | CLI 面（生产为 prep heredoc 内联写） | checkout 根 evidence/ | **登记理由** | 与 prep 内联写同形制；`tests/test_check_summary_focused_counts.py` chdir+重放锁定 |
| B9 | `i8_summarize_run.py:130` | `Path(args.out)`，`--out` 必填（CI `out/summary.md`） | I8 编排器 `:138/:217/:291/:380`，先 `mkdir -p out` | checkout 根 out/ | **登记理由** | 参数必填且父目录由步预建；非裸写 |
| B10 | `env_check_wall.py:84`、`wall_sync_job.py:46`、`merge_worker_deltas.py:122/:125`、`post_comment_hard.py:26`、`assemble_chain_facts.py:165/:177`、`compute_replan_gate.py:112`、`compute_validate_conclusion.py:83`、`project_state_write.py:106`、`foreman_run_patch.py:39` | `save_wall(..., wall_path)`；均 `--wall`/`--wall-patch` 驱动，默认 `foreman-run.json` | 各步 `--wall foreman-run.json`（如 `team.yml:490/:902/:1388/:4454/:4475`） | checkout 根墙文件，上传 artifact | **登记理由** | 参数驱动（非裸写）；墙文件是该轮的唯一权威制品，落位即上传根 |
| B11 | `session_supervisor.py:92/:154-157/:216/:283` | `--run-dir` 必填驱动 sentinel / stdout / stderr / outcome / mkdir | 仅测试面（全工作流零直接调用；生产用 `run_droid_session.py` GNU timeout） | 绝对 tmp run_dir（测试）；相对值将 cwd 相对 | **登记理由** | 无生产 CI 调用面，相对值不进入 pipeline；测试全传绝对目录 |
| B12 | `worker_salvage.py:597` | `evidence_dir / "manifest.json"`（`--evidence-dir` 默认 `"evidence"`） | 离线回放 CLI（非生产；生产走 B6 API） | 调用者 cwd 的 evidence/ | **登记理由** | 离线分析工具，显式参数可覆盖；生产路径为 API kwarg |
| B13 | `workflow_paths.py:11-12`（`GITHUB_WORKSPACE`/`REPO_ROOT` env→`Path.cwd()` 回退）、`foreman_run_lib.py:18-19`（`__file__` 锚） | 读侧路径锚（PYTHONPATH 构造/schema 路径） | 包装器/校验器启动 | 解析根目录，非写点 | **登记理由** | 既有的 env-锚 / `__file__`-锚两范式，是本次修复复用的先例 |

workflow 自身 heredoc 在 checkout 根写 `verdict.json` / `verdict.md`（`team.yml:1697/:1714/:2067/:2083/:3940/:3956/:4330/:4346`）、`team-plan.json`（`:391`）、`evidence/*`（prep 步）属同一 artifact-root 语义：脚本侧单源注入仅覆盖 `scripts/team/` 写面，CI 不注入的理由见下。

## 三、须改项清零与零未处置论证

1. **CI 不接线理由（附于 A1-A8 修复项）**：checkout 根就是 verdict artifact 的上传根（`team.yml:1778/:2140/:4026/:4405` 的 `path: verdict.json` / `verdict.md`），墙契约名 `validation.verdict_path="verdict.json"` 与 `artifacts[..].required_members=["verdict.json","verdict.md"]`（`adopt_verdict.py:533/:546`）被 schema/fixture 钉死；在未迁移上传步与墙键之前注入会破坏采认链。注入通道已就位（`FOREMAN_VERDICT_DIR`），本地/测试/离线调用面可用；CI 维持回退形态＝按契约落上传根。**这是一项修复 + 一项登记理由，非未处置。**
2. **A 类 8 项全修**（含读侧 A7/A8 防漂移）；**A9 为 M1 已修**；**B 类 13 项逐项登记理由**，均为参数驱动/会话相对/有意制品根/读侧锚，无一属于「cwd 依赖裸写落脏真树」的 W-19 同类潜伏缺陷。
3. **回归锁定**：新增 `tests/test_verdict_dir_injection.py`（3 例）——① cwd=repo 根 + 注入沙盒，adopt 后 repo 根零 `verdict.json`/`verdict.md`、墙契约名不变；② 无注入回退 cwd（既有 tmp_path 形态零改动绿）；③ `run_adopt_step` 经同源解析读取注入目录的 verdict 并产 `overall=pass`。负对照：修复前同测试 2 红（`test_verdict_injection_lands_in_sandbox_not_checkout_root`、`test_run_adopt_step_reads_injected_dir`），修复后 3 绿。

抽查命令（当轮实测）：`rg -n 'Path\("verdict\.(json|md)"\)|verdict_path|required_members' scripts/team/adopt_verdict.py scripts/team/run_adopt_step.py` —— 写/读点已全部改走 `verdict_artifact_dir()`；`rg -n 'export |GITHUB_ENV' .github/workflows/` 与本文第二表对齐（见 `docs/SWEEP-env载荷审计表.md`）。

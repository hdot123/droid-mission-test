# droid-mission-test
Factory droid mission behavior test - validator workers in development missions. Created 2026-11-16 for testing only.

Released under the [MIT License](LICENSE).

## 领班制流水线（v2.8.0）

v2.8.0 起（PR #757），领班（lead）不再手写整份 team-plan.json：计划改为**分段唯一手写源＋机器拼装**——lead 只在 `team/lead-plan-segments/` 下写 `00-header.json` 与 `process-<id>.json` 分段卡，`team-plan.json` 由工作流 Stitch 步（`scripts/team/lead_plan_segments.py` 的 `stitch` / `assert-ready`）在 Validate 步读取前自动拼装生成。计划形态为三态磁盘真相：`none`（无可拼装分段）/ `partial`（盘上有分段但含残留）/ `complete`（header＋全部卡片干净）。原先「整份计划与分段逐字对账」的等价闸已随双写产物一并删除。

进程卡 id 派生规则：由模块名 stem 派生——小写化、下划线转连字符，须匹配 `^[a-z0-9][a-z0-9-]*$`，且 id 与文件名一致（`process-<id>.json`）。

## 预算族回合测量（M2）

`scripts/team/turn_metrics.py` 提供回合级预算测量（字符量 / 速率 / 首响延迟）：

```bash
PYTHONPATH=scripts/team python -m turn_metrics <流工件或目录>
```

输入为单个流工件（`.jsonl` / `.log`）或运行目录；目录输入会递归查找 `droid-stream-*-run-*` 工件，未知文件自动跳过。加 `--json` 输出完整报告。相关文档：[回合测量数据表 r44–r51](docs/预算族-回合测量数据表-r44-r51.md)、[预算族治理方案呈批件](docs/预算族治理方案-呈批件.md)（待批清单 P-1～P-8，批准后另单实施）。

## 验收协议根治（v2.9，PR #835–#844）

第 54 轮 validator 被 480s 墙杀（exit 124）后整单 human_stop 的死法，经 `adversarial/round54-root-cure/` 三份对抗报告收敛后根治。要点：

- **I-5 自动重验**：首次 `draft_timeout` 不再终局 human_stop——`adopt_verdict.py` 写 `replan_gate.should_revalidate=true`，触发 `team.yml` 的 revalidate / revalidate2 job（只重跑 validator 会话、复用已上传证据包、`EXPECTED_MANIFEST_SHA` 不变、`revalidate_run_started` 哨兵保证至多 1 次）；二次失败仍 human_stop（fail-closed 保持）。改动了 `compute_replan_gate.py`、`compute_validate_conclusion.py` 与 schema 的 replan_gate 切片。
- **I-6 盘上产物优先**：采认以盘上产物完整性为准、不以退出码为准——完整草稿在盘（即使 exit 124）正常采认；`verdict-partial.json` 全盖 judgeable＋manifest sha 通过＋`--final` 收口时，由 `salvage_assemble.py` 机器组装草稿走正常采认（pytest_exit / conflicts / 机器闸照常适用）。
- **recorder CLI**：`scripts/team/salvage_verdict.py` 逐件落盘（读一件→recorder 一件），支持 `--conflict`（可重复）与 `--final`（收口标记，seal 粘性——迟到的补记不解封）。
- **S-2 机器闸**：HARD RULE 不再依赖模型如实报告——`adopt_verdict.py` 的 `machine_gate_reds` 在采认汇合点机器判定：`packs/<id>/checks-exit.json` 非零退出码（exit 127 pytest 不可用例外）或 `checks-failed.marker` 按内容判定为红（非 0 check exit / status 非法 / 不可解析，仅缺件为绿），模型 pass 被翻转并标注 `machine_gate` 证据。
- **validator prompt 单源模板**：两轮 prompt 抽成 `scripts/team/validator_prompt_template.py`（team.yml 四个渲染位 export `REPO_ROOT` 引用）；prompt 声明 team/handoffs、team/status 为协议自产物非冲突，计数以 prep 产的 `evidence/check-summary.json`（每卡聚焦 check 计数）为唯一权威。
- **worker 预装依赖（U-10）**：worker / worker2 会话前预装 `requirements-dev.txt`（第 54 轮 12/12 worker 首测 `No module named pytest` 的环境根因）。
- **V-3 上线门**：prompt 变更须先用真实证据包跑真会话验证 recorder 触发面（判据：流中 tool_call 的 parameters 含 `salvage_verdict` 且 tool_result 成功）。2026-11-26 重跑过门：A=4 / C=3 次 recorder tool_call；门证据与收档见 `docs/evidence/v3-gate-rerun/` 与 `docs/V-3-closeout-收档报告.md`。

## 工人席落盘根治（v2.10，R58-D）

第 58 轮 D 单暴露的「会话被机器墙杀死于落盘之前、已全绿工作作废＋二轮重做」死法，三个里程碑根治（全部机器判定，零模型参与）：

- **结构化结局上墙**：team.yml delta 记录步与 `scripts/team/write_worker_delta.py` / `merge_worker_deltas.py` 把 worker 会话结局按 session_outcome（ok / wall_killed / job_wall_cancelled，含 exit 137 与非零退出无 completion 形态）/ droid_exit_code / stream_tail_marker 三字段确定性分类上墙。
- **归责根治**：`scripts/team/attribution_reason.py` 让 validate/revalidate/validate2/revalidate2 四合并步按死因分支渲染——死因在场（wall_killed）输出中性归因措辞，死因不在场维持现行措辞逐字节不变（fail-closed）；replan 步把 worker-delta 死因事实注入输入面板（`compute_replan_gate.py` 消费），retry_note 不再把墙杀死工序错归为工人服从性问题。
- **补卷与模板**：`scripts/team/worker_salvage.py` prep 步补卷器按守卫四条件（全部机器判定）为墙杀死工序补齐证据包缺件；worker prompt 抽成单源模板 `scripts/team/worker_prompt_template.py`（含 verify 步守卫）；`checks-failed.marker` 与 validator prompt 一律按内容判定红（`marker_verdict.py`，仅缺件为绿）。r58 死亡链 verbatim 证据夹具入仓：`tests/fixtures/worker-r58d/`（含 sha256 对账与 ok-缺件对照）。

## 测试

```bash
pytest tests/ -q
python3 scripts/team/lint_workflow_foreman.py
python3 scripts/team/lint_workflow_wall_exits.py
python3 scripts/team/lint_gh_project_parse.py
python3 scripts/team/lint_workflow_budgets.py
python3 scripts/team/lint_workflow_needs.py
```

以上即 CI（foreman-wall contract workflow）在 push/PR 时运行的全部检查：契约测试子集＋五个 lint 脚本（foreman 接线、墙退出、Projects 解析、预算参数、needs 悬空引用）。

测试基线数字以 CI 为准（`foreman-wall contract` workflow 每次运行的 pytest 汇总行）——不在本文档硬编码，防文档漂移。

## 面墙骨架批施工（2026-11-29）

设计稿 v3.0 过三席对抗审＋大哥 16 项裁决后的首批施工（分支 `feat/wall-v3-skeleton`，每 feature 一 commit，全部带 `wall-registry-change: true` 声明）：

- **F1 施工前清理**（C1-C5）：`job_timeout_min` 键名另立＋三值一致契约（`tests/test_wall_v3_budget_keys.py`）＋锚句行号修正。
- **F2 门清单文件化**：`docs/specs/foreman-caps.v1.toml`（七席＋零号门，schema 一次定死）＋`scripts/team/check_seat_caps.py`（caps-gate 守卫，判词族七条定死、退出码三态）＋契约测试（`tests/test_seat_caps_contract.py`）。
- **F3 工人席收包装器**：worker/worker2 会话步废止裸 `timeout…900s droid exec`，改经 `scripts/team/run_droid_session.py --role worker`（与 lead/validator 接线口径同形）。工人席执法面＝`scripts/team/run_worker_session.py`：预算唯一来源＝门清单 `[seat.worker.budgets]`（不硬编码 900s）；会话级配置（工具白名单/写目标预授权/令牌 scope）从门清单确定性生成落 `session-config.json`；拒启 fail-loud（门清单键缺失→exit 2，会话永不启动）；会话子进程 GitHub 令牌机器置空；越界写扫描（判词 out-of-scope-write）对白名单外写入判红。同批：caps TOML `wrapper_mandate` 入册 worker/worker2、契约测试 mandate 锁扩、budgets lint 的 worker/900s 豁免分支废止（裸跑形态对全席一律红）、`tests/test_worker_wrapper.py` 常驻负例（拒启/越界写必死样本 28 例）。caps-gate 对真树 clean。

caps-gate 对真树 clean。

- **F4 体外执法监督者**：`scripts/team/session_supervisor.py` 与被执法会话异进程，终止序列照引擎 `run_lead.sh` 形制——写哨兵（`session-terminated.reason`，先行于任何信号，写失败 fail-loud）→ SIGTERM 进程组（负 PID 组信号，会话经 setsid 启动）→ 宽限窗 → 仍存活 SIGKILL 进程组；超时基座与包装器同源（读门清单 `soft_timeout_sec`，缺席回退 `droid_wall_sec`，无双轨）；E1 失效面负例（监督者被杀/哨兵不可写＝产物不采信，强制失败）常驻。
- **F5 必死样本族与延迟实测**：`tests/test_wall_v3_must_die.py` 17 例常驻负例——SL-1 恒挂桩五断言（退出码/哨兵在案/进程组真死/监督记录/产物不采信）、SL-3 伪造叙事桩（verdict schema 必拒无证据因果）、组件面归族核验＋集成闭环（包装器→杀链→哨兵→产物门同 run_dir 咬合）；执法延迟 T0/T1/T2 三时点 N≥5 采样取上界，实测剖面落 `tests/fixtures/wall-v3/latency.json`（合成式上界＝宽限＋SIGKILL 确认窗，非写死常数）。
- **F6 CI 接线与 PR**：`.github/workflows/foreman-wall-ci.yml` 恒跑面扩——骨架测试面（seat_caps 契约/包装器/监督者/必死样本/接线锁）逐文件点名入 pytest 步＋caps-gate 守卫步恒跑（零 step 级 if、零 continue-on-error，push+PR 两腿同面）＋`ci-ok` 聚合门禁（needs 收口、只认 success）；接线语义由 `tests/test_caps_ci_wiring.py` 锁定（恒跑恰一步/无 skip/无掩蔽/success-only 聚合/接线目标在树）；`wall-registry-change` 通道负例（改 caps TOML/守卫本体/CI 载体的变更集无声明行→判词 `wall-registry-change-undeclared` 红，tmp 探针树零真树污染）。

## user-testing round-2 修复批（skeleton-fix-round5，2026-11-29）

VAL-CI-001 终项＋文本回归收口（PR #977 追加提交）：

- **声明判词接真实执法点**：caps-gate 新增 `--pr-diff` 模式——PR base...HEAD diff 新增行作声明真源，逐行 strip 后与 `# wall-registry-change: true` 全等（散文提及/裸字样/常驻标记一律不算）；CI 的 `foreman-wall-ci.yml` PR 腿新增 changeset 守卫步（`git diff origin/base...HEAD` 落盘 RUNNER_TEMP 喂守卫，PR body 声明通道照引擎 U-3 形制；push 腿全树步兜底）。已提交的未声明墙本体变更由此可判红。
- **全树模式语义修正**：不再消费 TOML 常驻声明标记（那是 --changes 语义混入，曾致未声明变更集恒假绿）——全树专职 schema/不变式/接线执法；声明判词只在变更集模式（--changes/--pr-diff）执法。
- **接线锁同批改**：`tests/test_caps_ci_wiring.py` 守卫位锁改为「PR 腿恰有 changeset 守卫步（PR-only 门＋merge-base 三点 diff＋声明通道）＋push 腿全树兜底步」，新增变异负对照（删 changeset 步必红/退化为全树必红/剥 PR-only 门必红）；step 切片读取面扩到多行 `run: |` 块体。
- **文本回归收口**：树内锚对 HEAD 重锚（assemble 集群 :4441→:4463、:851→:862、TOML :4389→:4411 与 :851→:862 等预存错锚；BYOM/validate2/revalidate2 镜像集群全量实测重锚）＋`tests/test_team_yml_anchor_lock.py` 锚回归锁（全树 `team.yml:N`/`:N` 锚逐条内容解析＋历史 by-design 锚显式白名单须带「历史锚」语义标注）；README 基线计数改指 CI（删硬编码数字防再漂移）。

## 领班面墙 API 设计稿（v3.0，2026-11-27）

第 59 轮查实「组件手握无授权能力」一类问题后，本仓产出**设计稿 v3.0**（零施工）：`docs/领班制-面墙API设计稿-v3.md` 为唯一主稿，含 default-deny 总纲、十条硬规则逐条落位映射、三件套（逐席位门清单＋M-CAP 对位表／图外件清零清单＋钥匙台账／逐席位失败规范＋验收线）、换入判据、版本口径声明（v3.0 起版，作废 v2.7~v2.10 账面墙口径）、引擎未闭合项禁抄声明（VAL-M4-004/007、R-29 两门口径）与待大哥裁决清单。设计输入锚件在 `docs/wall-v3/`（form-basis／as-is-capability-inventory／seat-gates／handoff-schemas／out-of-graph-artifacts／failure-specs／acceptance-line-map）。设计稿自身的机器验证面是 `tests/test_wall_v3_design_contract.py`（结构断言＋锚点可解析断言，数据源 `tests/fixtures/wall-v3/design-contract.json`；引擎仓锚在该仓检出时本地验证，CI 自动跳过）。基线不变量全程保持：`pytest tests/ -q` 全绿＋五 lint 全绿；三席对抗审、大哥裁与施工另立后续流程。

## 三席对抗审交付（2026-11-29）

设计稿 v3.0 的三席独立对抗审已完成（审查对象 main@4f4c53a，引擎锚基准 460922c；三席 glm53-worker/sonnet-auditor/ds4-auditor 互不读对方产出＋终审 glm54-auditor 逐项回读原物裁决），报告见 `docs/领班制-面墙API设计稿-v3-三席对抗审.md`：15 项编号发现＝成立 10／降级 2／不成立 3，呈裁清单三档＝阻断 0／非阻断 6／建议 6；上使命 21/21 验证结论无翻案，另登记 5 项验证覆盖缺口（键值对质、裸锚文件归属、全称量词事实性、验收子断言可判定性、硬规则失败分支覆盖）。报告呈大哥裁，批准后另立施工 mission 承接呈裁清单处置与契约测试补强；本仓设计稿仍为零施工目标态，未做任何修改。

"""M2 防线契约测试（VAL-DEF-001/002/003/004）。

三件防线：
1. 同向锁：包装器机器可读 writes 声明 ↔ 必死 canary 的排除集同源；
   负对照（声明集增删一项 / 声明漂移）必红——证明锁是载荷的。
2. env 体积门：lint_workflow_foreman.py 的 E2BIG 禁令对违规样本判红、
   本仓现状判绿；负对照样本用 patch 临时注入违规行也必须红。
3. step-shell 复演常驻化：W-19/W-20 两族复演测试在套件＋CI 门内恒跑，
   三态覆盖范式（调用面/执行面/live 面）条款在案。

判别力红线：同向锁不得像 W-19 R2 旧豁免测试那样单臂空转——声明单臂
漂移就要红；两条控臂各独立判别。
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "team"))

import run_worker_session as wrapper


def _undeclared_writes(tree: ast.Module) -> list[str]:
    """AST 判据（守卫与变异负对照共用）：写点实参有没有不在声明集的字面量。"""
    decl = next(
        n.value
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(
            isinstance(t, ast.Name) and t.id == "WRAPPER_WRITES_DECLARATION"
            for t in n.targets
        )
    )
    declared = {
        v.value
        for k, v in zip(decl.keys, decl.values)
        if isinstance(k, ast.Constant)
        and k.value == "session_artifacts"
        and isinstance(v, (ast.Tuple, ast.List, ast.Set))
        for v in v.elts
        if isinstance(v, ast.Constant)
    }
    out: list[str] = []
    for n in ast.walk(tree):
        if not (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "write_text"
            and isinstance(n.func.value, ast.Call)
        ):
            continue
        # 判据＝写点「目标路径构造」里的字面量文件名（不是写入内容）：
        # `<dir> / SESSION_CONFIG_NAME` 是本仓唯一合法形态（名字绑声明
        # 常量）；变异加的 `Path("undeclared-cwd-residue.json")` 即红。
        target = n.func.value
        literals = [
            a.value
            for a in ast.walk(target)
            if isinstance(a, ast.Constant) and isinstance(a.value, str)
        ]
        for name in literals:
            if name not in declared:
                out.append(name)
    return out


def _canary_absence_checks(method: ast.FunctionDef) -> tuple[list[ast.UnaryOp], ast.For | None]:
    """canary 的 REPO_ROOT 产物不存在断言 + 唯一派生循环（守卫/变异共用）。"""
    loops = [n for n in ast.walk(method) if isinstance(n, ast.For)]
    loop = loops[0] if len(loops) == 1 else None
    checks = [
        n
        for n in ast.walk(method)
        if isinstance(n, ast.UnaryOp)
        and isinstance(n.op, ast.Not)
        and isinstance(n.operand, ast.Call)
        and isinstance(n.operand.func, ast.Attribute)
        and n.operand.func.attr == "exists"
        and isinstance(n.operand.func.value, ast.BinOp)
        and isinstance(n.operand.func.value.left, ast.Name)
        and n.operand.func.value.left.id == "REPO_ROOT"
    ]
    return checks, loop


def _canary_has_single_derived_exclusion(method: ast.FunctionDef) -> bool:
    """合法性＝恰好两条 REPO_ROOT 不存在断言：一条固定哨兵、一条派生循环。

    循环外手种第二个排除名（明写文件或符号绑定都会构成第三条）即红。
    """
    checks, loop = _canary_absence_checks(method)
    if loop is None:
        return False
    in_loop = {id(n) for n in ast.walk(loop)}
    derived = [
        n
        for n in checks
        if isinstance(n.operand.func.value.right, ast.Name)
        and n.operand.func.value.right.id == "artifact"
    ]
    return (
        len(checks) == 2
        and len(derived) == 1
        and id(derived[0]) in in_loop
    )


def _canary_method(tree: ast.Module) -> ast.FunctionDef:
    return next(
        n
        for cls in tree.body
        if isinstance(cls, ast.ClassDef) and cls.name == "TestFamilyRegistry"
        for n in cls.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "test_samples_write_only_inside_tmp"
    )


def _write_site_uses_declared_constant(tree: ast.Module) -> bool:
    """写点是否用声明常量做文件名（非字面量复述）——真绑定判据。"""
    fn = next(
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "_worker_write"
    )
    # 唯一写点助手：落盘前必须按声明集校验文件名（方向锁真正生效处），
    # 且声明项在 AST 上引用 SESSION_CONFIG_NAME（见 test_declaration_binding...）。
    reads_declaration = any(
        isinstance(n, ast.Assign)
        and any(
            isinstance(t, ast.Name) and t.id == "declared" for t in n.targets
        )
        and any(
            isinstance(c, ast.Name) and c.id == "WRAPPER_WRITES_DECLARATION"
            for c in ast.walk(n)
        )
        for n in ast.walk(fn)
    )
    gates_write_on_declaration = any(
        isinstance(n, ast.If)
        and "declared" in ast.unparse(n.test)
        and any(
            isinstance(c, ast.Call)
            and isinstance(c.func, ast.Name)
            and c.func.id == "WorkerRefuseLaunch"
            for c in ast.walk(n)
        )
        for n in ast.walk(fn)
    )
    writes_via_path = any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "write_text"
        and isinstance(n.func.value, ast.Name)
        and n.func.value.id == "path"
        for n in ast.walk(fn)
    )
    return reads_declaration and gates_write_on_declaration and writes_via_path


class TestWrapperWritesSameDirectionLock:
    """VAL-DEF-001：机器可读 writes 声明 ↔ canary 排除集同源。"""

    def test_declaration_is_machine_readable_and_covers_session_artifact(self):
        decl = wrapper.WRAPPER_WRITES_DECLARATION
        assert decl["schema_version"] == wrapper.SESSION_CONFIG_VERSION
        artifacts = tuple(decl["session_artifacts"])
        assert artifacts == (wrapper.SESSION_CONFIG_NAME,)
        # 持久化写入点唯一来源（preflight 真落点）也须在此声明中。
        assert wrapper.SESSION_CONFIG_NAME in artifacts

    def test_declaration_binding_is_read_from_the_real_write_site(self):
        """声明必须绑定到真实写点（AST 取证，不接受手写复述常量名）。

        run_worker_session 唯一的 session-config 落盘点必须使用声明项，
        且声明的 session_artifacts 直接引用同一常量（无第二个写死字面量）。
        """
        source = (ROOT / "scripts" / "team" / "run_worker_session.py").read_text(
            encoding="utf-8"
        )
        tree = ast.parse(source)
        decl_node = next(
            n.value
            for n in tree.body
            if isinstance(n, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id == "WRAPPER_WRITES_DECLARATION"
                for t in n.targets
            )
        )
        artifacts_value = next(
            v
            for k, v in zip(decl_node.keys, decl_node.values)
            if isinstance(k, ast.Constant) and k.value == "session_artifacts"
        )
        assert isinstance(artifacts_value, (ast.Tuple, ast.List, ast.Set))
        assert len(artifacts_value.elts) == 1, (
            "declaration must list exactly one wrapper session artifact"
        )
        elt = artifacts_value.elts[0]
        assert isinstance(elt, ast.Name) and elt.id == "SESSION_CONFIG_NAME", (
            "session_artifacts must bind the same constant used by the real write site"
        )

        write_fn = next(
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "worker_preflight"
        )
        helper = next(
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "_worker_write"
        )
        writes = [
            n
            for n in ast.walk(helper)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "write_text"
        ]
        assert writes, "no write_text call found in the single write helper"
        assert any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "_worker_write"
            for n in ast.walk(write_fn)
        ), "worker_preflight must route its write through the declared helper"
        assert _write_site_uses_declared_constant(tree), (
            "real write site must use the declared SESSION_CONFIG_NAME"
        )
        assert not _undeclared_writes(tree), (
            f"undeclared write at real write site: {_undeclared_writes(tree)}"
        )

    def test_canary_exclusion_derives_from_declaration(self):
        """canary :362 的排除名单全部来自派生循环（禁第二份写死名单）。"""
        canary = (ROOT / "tests" / "test_wall_v3_must_die.py").read_text(encoding="utf-8")
        assert "WRAPPER_WRITES_DECLARATION" in canary, (
            "canary must consume the wrapper's machine-readable writes declaration"
        )
        assert 'REPO_ROOT / "session-config.json"' not in canary, (
            "canary must not keep a second hand-maintained exclusion name"
        )
        assert 'for artifact in run_worker_session.WRAPPER_WRITES_DECLARATION[' in canary
        # AST 精确计数：canary 方法里 REPO_ROOT/... 的「不存在」断言有且只有
        # 一条且位于派生循环体内——循环外手写第二个排除名即红。
        tree = ast.parse(canary)
        method = _canary_method(tree)
        checks, loop = _canary_absence_checks(method)
        assert loop is not None, "canary must contain exactly one derived exclusion loop"
        assert ast.unparse(loop.iter) == "run_worker_session.WRAPPER_WRITES_DECLARATION['session_artifacts']"
        assert len(checks) == 2, (
            "artifact-absence checks must be exactly one sentinel + one derived loop body"
        )
        assert _canary_has_single_derived_exclusion(method), (
            "the artifact-absence check must live inside the derived loop and be unique"
        )

    def test_negative_control_planted_second_hardcoded_exclusion_is_red(self, tmp_path):
        """方向变异：在 canary 派生循环外种第二个写死排除名 → 本守卫必红。

        本测试是上一条 AST 精确计数守卫的负对照：把变异后的 canary 文件
        喂给同一套 AST 检查，必须检出「循环外的 REPO_ROOT 不存在断言」。
        """
        import shutil

        tree = tmp_path / "tree" / "tests"
        tree.mkdir(parents=True)
        shutil.copy(ROOT / "tests" / "test_wall_v3_must_die.py", tree / "test_wall_v3_must_die.py")
        canary = tree / "test_wall_v3_must_die.py"
        text = canary.read_text(encoding="utf-8")
        needle = "        for artifact in run_worker_session.WRAPPER_WRITES_DECLARATION[\"session_artifacts\"]:"
        assert needle in text
        text = text.replace(
            needle,
            '        assert not (REPO_ROOT / "ghost-config.json").exists()\n' + needle,
        )
        canary.write_text(text, encoding="utf-8")
        # 同一个 AST 判据在变异副本上必须红、在原版上必须绿（非恒红式）。
        assert not _canary_has_single_derived_exclusion(_canary_method(ast.parse(text)))
        clean = ast.parse(
            (ROOT / "tests" / "test_wall_v3_must_die.py").read_text(encoding="utf-8")
        )
        assert _canary_has_single_derived_exclusion(_canary_method(clean))

    def test_negative_control_undeclared_write_at_write_site_is_red(self, tmp_path):
        """方向变异：在真实写点注入不声明的 cwd 写 → 绑定守卫必红。

        变异的包装器副本在 worker_preflight 里加一行 cwd 相对写；本测试
        用与 test_declaration_binding_is_read_from_the_real_write_site 相同的
        AST 判据检查副本，必须检出「写点用了未声明名字」。
        """
        import shutil

        tree = tmp_path / "tree"
        (tree / "scripts" / "team").mkdir(parents=True)
        shutil.copy(ROOT / "scripts" / "team" / "run_worker_session.py", tree / "scripts" / "team" / "run_worker_session.py")
        wrapper_src = tree / "scripts" / "team" / "run_worker_session.py"
        text = wrapper_src.read_text(encoding="utf-8")
        needle = "    _worker_write(config_path, text)\n"
        assert needle in text
        # 变异：绕过助手，在写点处直接落一个未声明的 cwd 生成物（W-19 死法）。
        text = text.replace(
            needle,
            needle + '    Path("undeclared-cwd-residue.json").write_text("{}", encoding="utf-8")\n',
        )
        wrapper_src.write_text(text, encoding="utf-8")
        mutated = ast.parse(wrapper_src.read_text(encoding="utf-8"))
        undeclared = _undeclared_writes(mutated)
        assert "undeclared-cwd-residue.json" in undeclared, (
            f"mutation must be detected by the shared AST criterion: {undeclared}"
        )
        # 判据本身必须在未变异原版上为零命中（负对照不是恒红式）。
        clean = ast.parse((ROOT / "scripts" / "team" / "run_worker_session.py").read_text(encoding="utf-8"))
        assert _undeclared_writes(clean) == []
        # 运行时负对照：助手对未声明写必须拒启（不是只靠 AST 提醒）。
        import pytest as _pytest

        with _pytest.raises(wrapper.WorkerRefuseLaunch):
            wrapper._worker_write(Path("undeclared-cwd-residue.json"), "{}")

    def test_negative_control_declared_extra_artifact_makes_canary_red(self, tmp_path):
        """声明集增删一项即红：篡改声明副本，canary 派生断言必红。

        做法：把 canary 与包装器拷进临时树，往声明里加一项伪写位并在
        临时树根造一个同名文件——派生 canary 看到它就必须判红；原版
        （写死单名）看不到，因此本测试是真判别器。
        """
        import shutil

        tree = tmp_path / "tree"
        (tree / "tests").mkdir(parents=True)
        for name in ("test_wall_v3_must_die.py", "test_worker_wrapper.py"):
            shutil.copy(ROOT / "tests" / name, tree / "tests" / name)
        for needed in ("test_seat_caps_contract.py", "test_wall_v3_design_contract.py"):
            shutil.copy(ROOT / "tests" / needed, tree / "tests" / needed)
        shutil.copytree(ROOT / "tests" / "fixtures", tree / "tests" / "fixtures")
        scripts = tree / "scripts" / "team"
        scripts.mkdir(parents=True)
        for src in (ROOT / "scripts" / "team").glob("*.py"):
            shutil.copy(src, scripts / src.name)
        shutil.copytree(ROOT / "docs", tree / "docs")
        shutil.copytree(ROOT / ".github", tree / ".github")

        # 篡改声明：新增一个伪生成物名（写位声明漂移）。
        wrapper_src = scripts / "run_worker_session.py"
        text = wrapper_src.read_text(encoding="utf-8")
        text = text.replace(
            '"session_artifacts": (SESSION_CONFIG_NAME,),',
            '"session_artifacts": (SESSION_CONFIG_NAME, "ghost-config.json"),',
        )
        wrapper_src.write_text(text, encoding="utf-8")
        # 临时树根落伪生成物：派生 canary 必须因为它而红。
        (tree / "ghost-config.json").write_text("{}", encoding="utf-8")

        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_wall_v3_must_die.py::TestFamilyRegistry::test_samples_write_only_inside_tmp",
                "-q",
                "-p",
                "no:cacheprovider",
            ],
            cwd=tree,
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode != 0, (
            "declaration drift must make the derived canary red; it stayed green"
        )
        assert "family must never write wrapper artifacts into the real tree" in (
            proc.stdout + proc.stderr
        ), proc.stdout[-2000:] + proc.stderr[-2000:]


class TestEnvBulkGate:
    """VAL-DEF-002：workflow env 体积门（E2BIG）。"""

    LINT = ROOT / "scripts" / "team" / "lint_workflow_foreman.py"
    SAMPLE = ROOT / "tests" / "fixtures" / "defense" / "env-bulk-sample.yml"

    @staticmethod
    def _run_lint(workflow: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(TestEnvBulkGate.LINT), "--workflow", str(workflow)],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )

    def test_forbidden_table_has_e2big_verdict(self):
        src = self.LINT.read_text(encoding="utf-8")
        assert "E2BIG" in src
        assert "export" in src and "[A-Z][A-Z0-9_]*JSON" in src
        assert "GITHUB_ENV" in src

    def test_current_tree_lint_is_green(self):
        proc = self._run_lint(ROOT / ".github" / "workflows" / "team.yml")
        assert proc.returncode == 0, proc.stderr
        assert "E2BIG" not in proc.stderr

    def test_negative_control_sample_is_red_with_e2big(self):
        proc = self._run_lint(self.SAMPLE)
        assert proc.returncode == 1
        assert "E2BIG" in proc.stderr, proc.stderr

    @staticmethod
    def _isolated_dir(tmp_path: Path, tag: str) -> Path:
        """每毒一个独立目录——lint 会扫 --workflow 同目录全部 *.yml 兄弟，
        共享 tmp_path 会让一条禁令被兄弟样本的违规假红（DL-3 根因）。"""
        d = tmp_path / tag
        d.mkdir()
        return d

    @staticmethod
    def _assert_red_for_arm(workflow: Path, arm: str):
        d = workflow.parent
        siblings = [p.name for p in d.glob("*.yml") if p.name != workflow.name]
        assert not siblings, f"poison directory must contain a single sample: {siblings}"
        proc = TestEnvBulkGate._run_lint(workflow)
        assert proc.returncode == 1 and "E2BIG" in proc.stderr, (
            f"{arm} poison must be red: {proc.stderr}"
        )
        assert arm in proc.stderr, f"{arm} arm must be named in the verdict: {proc.stderr}"

    def test_bare_export_arm_is_independently_red(self, tmp_path: Path):
        """arm 1/3：bare `export RUNS_JSON`（无右值）——单一孤立毒样本。"""
        d = self._isolated_dir(tmp_path, "bare")
        wf = d / "bad.yml"
        wf.write_text("name: bad\nsteps:\n  run: |\n      export RUNS_JSON\n", encoding="utf-8")
        self._assert_red_for_arm(wf, "without a bounded channel")

    def test_export_assignment_arm_is_independently_red(self, tmp_path: Path):
        """arm 2/3：单行 `export JSON=$(...)`——单一孤立毒样本。"""
        d = self._isolated_dir(tmp_path, "assign")
        wf = d / "bad.yml"
        wf.write_text(
            "name: bad\nsteps:\n  run: |\n      export RUNS_JSON=$(gh api repos/x)\n",
            encoding="utf-8",
        )
        self._assert_red_for_arm(wf, "large JSON payload into env")

    def test_github_env_append_arm_is_independently_red(self, tmp_path: Path):
        """arm 3/3：向 `$GITHUB_ENV` 追加大 JSON——单一孤立毒样本。"""
        d = self._isolated_dir(tmp_path, "env")
        wf = d / "bad.yml"
        wf.write_text(
            'name: bad\nsteps:\n  run: |\n      echo "DATA_JSON=[]" >> "$GITHUB_ENV"\n',
            encoding="utf-8",
        )
        self._assert_red_for_arm(wf, "appends a JSON payload to GITHUB_ENV")

    def test_each_committed_sample_locks_its_own_arm(self, tmp_path: Path):
        """三个 committed 样本逐一带进独立目录，一条正则只能由自己的样本判红。"""
        fixtures = (
            ("env-bulk-bare-export.yml", "without a bounded channel"),
            ("env-bulk-export-assignment.yml", "large JSON payload into env"),
            ("env-bulk-github-env.yml", "appends a JSON payload to GITHUB_ENV"),
        )
        for i, (name, arm) in enumerate(fixtures):
            d = self._isolated_dir(tmp_path, f"fixture-{i}")
            wf = d / "sample.yml"
            wf.write_bytes((ROOT / "tests" / "fixtures" / "defense" / name).read_bytes())
            self._assert_red_for_arm(wf, arm)


class TestReplayAlwaysOn:
    """VAL-DEF-003：两族复演测试随全量与 CI 恒跑；三态条款在案。"""

    def test_w19_replay_suite_is_present(self):
        wrapper = (ROOT / "tests" / "test_worker_wrapper.py").read_text(encoding="utf-8")
        assert "class TestSessionDirSandbox" in wrapper
        assert "monkeypatch.chdir(REPO_ROOT)" in wrapper

    def test_w20_replay_suite_is_present(self):
        gate = (ROOT / "tests" / "test_env_check_gate_shell.py").read_text(encoding="utf-8")
        assert "class TestGateStepReplay" in gate
        assert "bash" in gate and "-eo" in gate and "pipefail" in gate
        assert "test_negative_control_legacy_env_export_shape_is_red" in gate

    def test_both_replay_files_are_in_full_suite_and_ci_subset(self):
        ci = (ROOT / ".github" / "workflows" / "foreman-wall-ci.yml").read_text(encoding="utf-8")
        assert "test_worker_wrapper.py" in ci
        assert "test_env_check_gate_shell.py" in ci, (
            "W-20 step-shell replay must be in the always-on CI pytest step"
        )

    DOCTRINE_DOC = ROOT / "docs" / "验收三态覆盖范式与基线口径.md"

    def test_three_surface_doctrine_is_recorded(self):
        text = self.DOCTRINE_DOC.read_text(encoding="utf-8")
        assert "三态覆盖" in text
        assert "调用面" in text and "执行面" in text and "live 面" in text
        assert "禁止调用面绿冒充执行面绿" in text
        assert "chdir" in text

    def test_baseline_numbers_are_current(self):
        text = self.DOCTRINE_DOC.read_text(encoding="utf-8")
        assert "187 passed" in text and "过时" in text  # 明确标为旧数
        assert "1728 passed" in text and "~52s" in text
        assert "870 passed" in text and "~24s" in text

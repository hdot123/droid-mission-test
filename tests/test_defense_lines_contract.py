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

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "team"))

import run_worker_session as wrapper


class TestWrapperWritesSameDirectionLock:
    """VAL-DEF-001：机器可读 writes 声明 ↔ canary 排除集同源。"""

    def test_declaration_is_machine_readable_and_covers_session_artifact(self):
        decl = wrapper.WRAPPER_WRITES_DECLARATION
        assert decl["schema_version"] == wrapper.SESSION_CONFIG_VERSION
        artifacts = tuple(decl["session_artifacts"])
        assert artifacts == (wrapper.SESSION_CONFIG_NAME,)
        # 持久化写入点唯一来源（preflight 真落点）也须在此声明中。
        assert wrapper.SESSION_CONFIG_NAME in artifacts

    def test_canary_exclusion_derives_from_declaration(self):
        """canary :362 的排除名单由声明派生（禁第二份写死名单）。"""
        canary = (ROOT / "tests" / "test_wall_v3_must_die.py").read_text(encoding="utf-8")
        assert "WRAPPER_WRITES_DECLARATION" in canary, (
            "canary must consume the wrapper's machine-readable writes declaration"
        )
        assert 'REPO_ROOT / "session-config.json"' not in canary, (
            "canary must not keep a second hand-maintained exclusion name"
        )
        assert 'for artifact in run_worker_session.WRAPPER_WRITES_DECLARATION[' in canary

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

    def test_negative_control_bare_export_and_github_env_both_red(self, tmp_path):
        for i, poison in enumerate(
            (
                "          export RUNS_JSON\n",
                '          echo "DATA_JSON=[]" >> "$GITHUB_ENV"\n',
            )
        ):
            wf = tmp_path / f"bad-{i}.yml"
            wf.write_text("name: bad\nsteps:\n  run: |\n" + poison, encoding="utf-8")
            proc = self._run_lint(wf)
            assert proc.returncode == 1 and "E2BIG" in proc.stderr, (
                f"poison #{i} must be red: {proc.stderr}"
            )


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

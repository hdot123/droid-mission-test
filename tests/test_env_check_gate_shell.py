"""W-20 execution-surface replay: env-check gate-step shell under a fake gh.

The D-run corpse (job 141404200341) died with exit 126 ("Argument list too
long") because the gate step exported the whole in-flight-runs JSON into the
step environment: ~28KB per in-flight team run, past the Linux per-string
exec ceiling (MAX_ARG_STRLEN = 131,072B) at the 4th concurrent team — every
later exec in the step (python3, cat) then detonated.

These tests replay the REAL gate-step shell (extracted from
.github/workflows/env-check.yml at test time) in a staged workspace with a
fake gh (PATH stub) serving 5 in-flight runs x >=28KB each, under an explicit
Linux exec-budget mirror (the macOS host tolerates ~1MB single env strings,
so the Linux ceiling is enforced by a shell guard to keep the contract
portable). Assertions follow VAL-W20-003: zero E2BIG, cat executes, COUNT
carries the fake total_count correctly. A negative control replays the
pre-fix payload shape (whole JSON exported into env) and must die at the
budget with exit 126 — the exact corpse mechanics, including the
`2>/dev/null || echo "?"` mask hiding the first detonation.
"""

import json
import os
import re
import shlex
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_CHECK_YML = REPO_ROOT / ".github" / "workflows" / "env-check.yml"

# Linux per-string execve ceiling (include/uapi/linux/binfmts.h).
MAX_ARG_STRLEN = 131072
# Corpse scale: ~28KB of run JSON per in-flight team run.
PER_RUN_FLOOR = 28 * 1024
IN_FLIGHT_TEAMS = 5

# Guard mirrors Linux execve semantics: before running a command, reject
# with exit 126 when any argv string or any exported env value exceeds
# MAX_ARG_STRLEN. The command runs as a child (not exec-replacement): on a
# real Linux runner the E2BIG fires in the forked child's execve — command
# substitution or simple command — which is exactly where the corpse died.
# exit 126 terminates only the current shell context (the substitution
# child, or the whole step when invoked at top level), so a poisoned env
# kills the step the way the kernel would. compgen -e is a builtin, so the
# scan itself never execs.
_E2BIG_GUARD = """\
enforce_max_arg_strlen() {
  local k ref val s
  for s in "$@"; do
    if [ "${#s}" -gt 131072 ]; then
      echo "enforce_max_arg_strlen: Argument list too long" >&2
      exit 126
    fi
  done
  while IFS= read -r k; do
    ref="$k"
    val="${!ref}"
    if [ "${#val}" -gt 131072 ]; then
      echo "enforce_max_arg_strlen: Argument list too long (env $k)" >&2
      exit 126
    fi
  done < <(compgen -e)
  "$@"
}
"""

# Route the corpse exec trio (gh producer, python3 COUNT parser, cat
# renderer) through the budget guard. Everything else in the gate shell is
# small-argv and never sees a poisoned env in the fixed shape.
_EXEC_TRIO = re.compile(
    r"(?m)^([ \t]*(?:if )?(?:[A-Z_]+=)?\$?\(?)((?:python3|cat|gh)\b)"
)

# Verbatim pre-fix gate tail (:214-216 at main@704e85a) plus the render cat
# that killed the corpse — kept as an explicit constant so the negative
# control stays independent of future yml edits.
_LEGACY_GATE_TAIL = (
    'if RUNS_JSON=$(gh api "repos/${GITHUB_REPOSITORY}/actions/workflows/team.yml/runs'
    '?status=in_progress&per_page=20" 2> runs-err.txt); then\n'
    "  export RUNS_JSON\n"
    "  COUNT=$(python3 -c \"import json,os; "
    "print(json.loads(os.environ['RUNS_JSON']).get('total_count', 0))\" "
    '2>/dev/null || echo "?")\n'
    "fi\n"
    ": > env-check-results.tsv\n"
    'cat env-check-results.tsv\n'
)

_FAKE_GH = """\
#!/usr/bin/env bash
# Fake gh for the gate-step replay: serves the two read-only API calls the
# env-check gate step makes, honoring --jq the way real gh does (gh runs the
# filter locally; the response body never enters the caller's env). Never
# touches the network. The runs endpoint serves the staged payload regardless
# of per_page — the fixed shell must survive a monster response because the
# JSON only crosses the pipe.
jq_filter=""
endpoint="$*"
while [ "$#" -gt 0 ]; do
  case "$1" in
    --jq) jq_filter="$2"; shift 2 ;;
    *) shift ;;
  esac
done
case "$endpoint" in
  *actions/permissions/workflow*)
    printf '{"default_workflow_permissions":"write","can_approve_pull_request_reviews":true}'
    ;;
  *workflows/team.yml/runs*)
    if [ -n "$jq_filter" ]; then
      cat "${FAKE_RUNS_JSON:?FAKE_RUNS_JSON not set}" | \\
        python3 -c "import json, sys; print(json.load(sys.stdin)['total_count'])"
    else
      cat "${FAKE_RUNS_JSON:?FAKE_RUNS_JSON not set}"
    fi
    ;;
  *)
    echo "fake-gh: unexpected endpoint: $*" >&2
    exit 1
    ;;
esac
"""

_FAKE_YQ = """\
#!/usr/bin/env bash
# Fake yq: any file parses; emits a permissions doc with the three write
# scopes so the team.yml permission-block check passes inside the replay.
printf '{"contents":"write","issues":"write","pull-requests":"write"}'
"""


def _extract_gate_shell(yml_path: Path) -> str:
    """Extract the gate step's run-block shell from the workflow YAML.

    Pure text scan (same file the lints read): find `id: gate`, then its
    `run: |` literal block; block lines carry a 10-space YAML indent that is
    stripped here, so the returned shell is exactly what GitHub hands to
    bash inside the step.
    """
    lines = yml_path.read_text(encoding="utf-8").splitlines()
    gate_at = next(i for i, ln in enumerate(lines) if ln.strip() == "id: gate")
    run_at = next(
        i for i in range(gate_at, len(lines)) if lines[i].strip() == "run: |"
    )
    body: list[str] = []
    for ln in lines[run_at + 1 :]:
        if ln.strip() == "":
            body.append("")
            continue
        if len(ln) - len(ln.lstrip(" ")) < 10:
            break
        body.append(ln[10:])
    while body and body[-1] == "":
        body.pop()
    return "\n".join(body) + "\n"


def _build_runs_payload(total_count: int, per_run_floor: int | None) -> bytes:
    """Build a fake /runs API response.

    With a floor, every listed run carries a padded head_commit so the run
    JSON is at least floor-sized (the corpse showed ~28KB per in-flight run:
    head_commit body plus repository mirrors). total_count is what the gate
    step must recover.
    """
    if per_run_floor is None:
        return json.dumps({"total_count": total_count, "workflow_runs": []}).encode()
    listed = []
    for i in range(total_count):
        run = {
            "id": 46281327537 + i,
            "name": "Team Foreman Run",
            "head_branch": f"fix/replay-{i:02d}",
            "head_sha": "f" * 40,
            "status": "in_progress",
            "conclusion": None,
            "created_at": "2026-12-02T00:00:00Z",
            "run_number": 60 + i,
            "event": "issue_comment",
            "display_title": f"[工序] replay run {i}",
            "url": (
                "https://api.github.com/repos/hdot123/droid-mission-test"
                f"/actions/runs/{46281327537 + i}"
            ),
        }
        probe = len(json.dumps(run, ensure_ascii=False))
        run["head_commit"] = {
            "id": "f" * 40,
            "message": "w20-replay-padding " + "p" * (per_run_floor - probe + 128),
            "timestamp": "2026-12-02T00:00:00Z",
        }
        listed.append(run)
    return json.dumps(
        {"total_count": total_count, "total_workers": 24, "workflow_runs": listed},
        ensure_ascii=False,
    ).encode()


def _stage(tmp_path: Path, payload: bytes) -> dict[str, Path]:
    """Build the replay workspace: checkout-shaped tree, PATH stubs, payload."""
    workdir = tmp_path / "gate-step"
    wf_dir = workdir / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    (wf_dir / "team.yml").write_text("name: replay-team\n", encoding="utf-8")
    (wf_dir / "probe.yml").write_text("name: replay-probe\n", encoding="utf-8")
    runner_tmp = workdir / "runner-tmp"
    runner_tmp.mkdir()
    stub_dir = workdir / "bin"
    stub_dir.mkdir()
    for name, content in (("gh", _FAKE_GH), ("yq", _FAKE_YQ)):
        stub = stub_dir / name
        stub.write_text(content, encoding="utf-8")
        stub.chmod(0o755)
    payload_path = workdir / "fake-runs.json"
    payload_path.write_bytes(payload)
    github_output = workdir / "github-output.txt"
    github_output.write_text("", encoding="utf-8")
    return {
        "workdir": workdir,
        "stub_dir": stub_dir,
        "payload_path": payload_path,
        "github_output": github_output,
    }


def _replay_env(stage: dict[str, Path]) -> dict[str, str]:
    """The env block the runner injects for the gate step (names only)."""
    env = {
        "PATH": f"{stage['stub_dir']}:" + os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "en_US.UTF-8",
        "HOME": str(stage["workdir"]),
        "GITHUB_REPOSITORY": "hdot123/droid-mission-test",
        "GITHUB_OUTPUT": str(stage["github_output"]),
        "GH_TOKEN": "replay-fake-token",
        "RUNNER_TEMP": str(stage["workdir"] / "runner-tmp"),
        "ISSUE_NUMBER": "0",
        "PROJECT_NUMBER": "0",
        "FAKE_RUNS_JSON": str(stage["payload_path"]),
    }
    for name in (
        "FACTORY_API_KEY",
        "WORKER_CI_KEY",
        "GW_TOKEN_KNOWN",
        "GO_GITHUB_RUN_TOKEN",
        "PROJECTS_STATE_PAT",
    ):
        env[f"S_{name}"] = "replay-present"
    return env


def _replay(shell: str, stage: dict[str, Path]) -> subprocess.CompletedProcess:
    guarded = _EXEC_TRIO.sub(r"\1enforce_max_arg_strlen \2", _E2BIG_GUARD + shell)
    # GitHub runs `run:` blocks under `bash -e` (errexit), so the replay must
    # use the runner's real shell form. Plain `bash -c` is more forgiving and
    # hides errexit regressions (the exact gap that let the bare-assignment
    # gate shape ship green while the gh-failure path aborted silently).
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", guarded],
        check=False,
        cwd=str(stage["workdir"]),
        env=_replay_env(stage),
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestGateStepShape:
    """Invocation-face pins (VAL-W20-001/002) on the extracted shell."""

    def test_no_json_export_and_no_mask_in_gate_shell(self):
        shell = _extract_gate_shell(ENV_CHECK_YML)
        assert not re.search(r"export\s+[A-Za-z_]*JSON", shell), (
            "gate step exports a JSON payload into env (W-20 corpse shape)"
        )
        assert "RUNS_JSON" not in shell, "runs JSON still lands in env"
        assert 'os.environ["API_JSON"]' not in shell, (
            "permissions JSON still consumed from env"
        )
        assert '|| echo "?"' not in shell, "echo-? mask is back"
        assert "2>/dev/null" not in shell, (
            "stderr-discarding mask in gate shell hides first failures"
        )

    def test_total_count_is_jq_pipe_with_per_page_1(self):
        shell = _extract_gate_shell(ENV_CHECK_YML)
        line = next(
            ln
            for ln in shell.splitlines()
            if "total_count" in ln and "gh api" in ln
        )
        assert "--jq" in line, "total_count must come from gh --jq pipe filtering"
        assert "'.total_count'" in line
        assert "per_page=1" in line, "per_page must stay at 1 (payload cap)"

    def test_count_capture_is_errexit_safe_if_form(self):
        """VAL-W20-002 regression pin: the COUNT capture must be `if
        CMD; then` (errexit-immune), never a bare `VAR=$(cmd)` followed by
        `if [ "$?" -eq 0 ]` — GitHub runs run: blocks under `bash -e`, and
        the bare shape aborts the step before the else branch can show the
        raw gh error (the corpse the gh-failure replay keeps dead).
        """
        shell = _extract_gate_shell(ENV_CHECK_YML)
        capture = next(
            ln
            for ln in shell.splitlines()
            if "gh api" in ln and "total_count" in ln
        )
        assert re.match(r"\s*if\s+\w+=\$\(gh api", capture), (
            f"COUNT capture must be an `if VAR=$(gh api ...); then` line "
            f"(errexit-immune), got: {capture!r}"
        )
        assert re.search(r"\); then\s*(#|$)", capture), (
            f"the capture line must close its own if-head with `; then`, "
            f"got: {capture!r}"
        )


class TestGateStepReplay:
    """Execution-face replay (VAL-W20-003): real bash, real exit codes."""

    def test_replay_5x28kb_in_flight_zero_e2big_cat_ok_count_correct(self, tmp_path):
        payload = _build_runs_payload(IN_FLIGHT_TEAMS, PER_RUN_FLOOR)
        assert len(payload) >= IN_FLIGHT_TEAMS * PER_RUN_FLOOR, (
            "fixture payload must reproduce the corpse scale"
        )
        for raw in json.loads(payload)["workflow_runs"]:
            assert len(json.dumps(raw, ensure_ascii=False).encode()) >= PER_RUN_FLOOR
        stage = _stage(tmp_path, payload)
        proc = _replay(_extract_gate_shell(ENV_CHECK_YML), stage)
        assert proc.returncode == 0, (
            f"gate step died: rc={proc.returncode}\nstderr tail:\n{proc.stderr[-3000:]}"
        )
        combined = proc.stdout + proc.stderr
        assert "Argument list too long" not in combined, (
            "E2BIG leaked into the fixed shape"
        )
        rows = (stage["workdir"] / "env-check-results.tsv").read_text(
            encoding="utf-8"
        ).splitlines()
        concurrent = [ln for ln in rows if "\t并发队伍\t" in ln]
        assert concurrent == [
            (
                "WARN\t并发队伍\t已有 5 条 team run 在飞；同工单由 team workflow 的"
                " concurrency 分组排队，不同工单请人工确认"
            ),
        ], f"COUNT did not survive the pipe correctly: {concurrent}"
        assert stage["github_output"].read_text(encoding="utf-8") == "ok=true\n"

    def test_replay_zero_in_flight_still_reports_pass_row(self, tmp_path):
        stage = _stage(tmp_path, _build_runs_payload(0, None))
        proc = _replay(_extract_gate_shell(ENV_CHECK_YML), stage)
        assert proc.returncode == 0, f"gate step died: rc={proc.returncode}"
        rows = (stage["workdir"] / "env-check-results.tsv").read_text(
            encoding="utf-8"
        ).splitlines()
        concurrent = [ln for ln in rows if "\t并发队伍\t" in ln]
        assert concurrent == ["PASS\t并发队伍\t在飞 team run 数 = 0"], concurrent

    def test_replay_non_integer_count_fails_step_loudly(self, tmp_path):
        """VAL-W20-002 execution face: a gh --jq result that is not an
        integer must FAIL the step with the raw value shown — the old shell
        masked this case into a silent WARN via `|| echo "?"`.

        The FAIL branch sets HARD_FAIL=1 and exits 1 at the step tail; under
        `-e` that exit is the sanctioned final exit of the step, so it must
        happen as the last command. The row assertions below run on the TSV
        the step wrote before exiting.
        """
        payload = json.dumps(
            {"total_count": "oops", "workflow_runs": []}, ensure_ascii=False
        ).encode()
        stage = _stage(tmp_path, payload)
        proc = _replay(_extract_gate_shell(ENV_CHECK_YML), stage)
        assert proc.returncode == 1, (
            f"non-integer COUNT must fail the gate step; rc={proc.returncode}"
        )
        rows = (stage["workdir"] / "env-check-results.tsv").read_text(
            encoding="utf-8"
        ).splitlines()
        concurrent = [ln for ln in rows if "\t并发队伍\t" in ln]
        assert concurrent == [
            "FAIL\t并发队伍\t在飞 run 数不是整数：gh --jq 输出 [oops]"
        ], concurrent
        assert stage["github_output"].read_text(encoding="utf-8") == "ok=false\n"

    def test_negative_control_legacy_env_export_shape_is_red(self, tmp_path):
        stage = _stage(tmp_path, _build_runs_payload(IN_FLIGHT_TEAMS, PER_RUN_FLOOR))
        proc = _replay(_LEGACY_GATE_TAIL, stage)
        assert proc.returncode == 126, (
            f"legacy export shape must die on the exec budget; rc={proc.returncode}"
        )
        assert "Argument list too long" in proc.stderr or (
            proc.returncode == 126 and proc.stderr == ""
        ), (
            "legacy shape must die at the budget guard (exit 126); the guard's "
            "stderr is silenced by errexit when the trip happens inside a "
            "command substitution"
        )
        assert proc.stdout.strip() == "", (
            "the echo-? mask let a COUNT result through; mask semantics changed"
        )

    def test_replay_gh_failure_shows_raw_error_without_aborting(self, tmp_path):
        """VAL-W20-002 execution face, gh-failure class: when the gh stub
        fails (HTTP 403 etc.) the step must NOT abort at the COUNT capture
        under errexit; the raw stderr must surface in the step log and the
        WARN row must be written with the error text.

        Regression guard: the bare-assignment + `if [ "$?" -eq 0 ]` shape
        dies at the capture under `bash -e` (the runner form), leaving zero
        rows, an empty GITHUB_OUTPUT, and the raw error trapped in
        runs-err.txt — the exact corpse this test keeps dead.
        """
        raw_error = (
            "gh: HTTP 403: Resource not accessible by integration "
            "(https://api.github.com/repos/hdot123/droid-mission-test/...)"
        )
        stage = _stage(tmp_path, _build_runs_payload(IN_FLIGHT_TEAMS, PER_RUN_FLOOR))
        stub = stage["stub_dir"] / "gh"
        stub.write_text(
            "#!/usr/bin/env bash\n"
            f"echo {shlex.quote(raw_error)} >&2\nexit 1\n",
            encoding="utf-8",
        )
        stub.chmod(0o755)
        proc = _replay(_extract_gate_shell(ENV_CHECK_YML), stage)
        combined = proc.stdout + proc.stderr
        assert "HTTP 403" in combined, (
            f"raw gh error never reached the step log; rc={proc.returncode}\n"
            f"stdout tail:\n{proc.stdout[-2000:]}\nstderr tail:\n{proc.stderr[-2000:]}"
        )
        rows = (stage["workdir"] / "env-check-results.tsv").read_text(
            encoding="utf-8"
        ).splitlines()
        concurrent = [ln for ln in rows if "\t并发队伍\t" in ln]
        assert len(concurrent) == 1, (
            f"check #7 must land exactly one visible row, got: {concurrent}"
        )
        assert "HTTP 403" in concurrent[0], (
            f"the raw error must be carried into the results row: {concurrent}"
        )
        assert stage["github_output"].read_text(encoding="utf-8") != "", (
            "GITHUB_OUTPUT must still be written on the gh-failure path"
        )

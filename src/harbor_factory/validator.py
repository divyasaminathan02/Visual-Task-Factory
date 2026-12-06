"""Validation, ground-truth isolation audit, and local oracle/negative verifier for Harbor packages."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from pydantic import BaseModel, Field

REQUIRED_RELATIVE_FILES = (
    "task.toml",
    "instruction.md",
    "README.md",
    "environment/Dockerfile",
    "environment/panel.png",
    "solution/solve.sh",
    "tests/Dockerfile",
    "tests/test.sh",
    "tests/test_outputs.py",
)


class HarborPackageValidationResult(BaseModel):
    package_dir: str
    harbor_task_id: str
    structure_valid: bool
    schema_valid: bool
    gt_isolated: bool
    oracle_passed: bool
    negative_rejected: bool
    passed: bool
    details: list[str] = Field(default_factory=list)


class HarborSuiteValidationReport(BaseModel):
    harbor_version: str
    harbor_cli_available: bool
    docker_daemon_available: bool
    docker_status_note: str
    total_packages: int
    passed_packages: int
    oracle_pass_count: int
    negative_reject_count: int
    results: list[HarborPackageValidationResult] = Field(default_factory=list)


def _check_docker_daemon() -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=8,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return True, f"Docker daemon running (ServerVersion {proc.stdout.strip()})"
        return False, (proc.stderr or proc.stdout or "Docker daemon not running").strip().splitlines()[0]
    except Exception as exc:
        return False, f"Docker check failed: {exc}"


def _validate_toml_with_harbor(task_toml_path: Path, harbor_py: Path) -> tuple[bool, str]:
    if not harbor_py.exists():
        # Fallback structural TOML check if .venv_harbor is absent (e.g. CI)
        data = tomllib.loads(task_toml_path.read_text(encoding="utf-8"))
        ok = data.get("schema_version") == "1.4" and "task" in data and "verifier" in data
        return ok, "TOML structural check (harbor venv not present)"

    code = (
        "import tomllib, pathlib; from harbor.models.task.config import TaskConfig; "
        f"TaskConfig.model_validate(tomllib.loads(pathlib.Path(r'{task_toml_path}').read_text(encoding='utf-8'))); "
        "print('HARBOR_SCHEMA_OK')"
    )
    proc = subprocess.run([str(harbor_py), "-c", code], capture_output=True, text=True, timeout=20)
    if proc.returncode == 0 and "HARBOR_SCHEMA_OK" in proc.stdout:
        return True, "Validated via harbor==0.25.0 TaskConfig"
    return False, (proc.stderr or proc.stdout).strip()


def _run_verifier_pytest(test_outputs_path: Path, answer_text: str) -> bool:
    with tempfile.TemporaryDirectory() as td:
        ans_path = Path(td) / "answer.txt"
        ans_path.write_text(answer_text, encoding="utf-8")
        env = dict(os.environ)
        env["IVB_ANSWER_PATH"] = str(ans_path)
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", str(test_outputs_path)],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        return proc.returncode == 0


def _extract_expected_from_test(test_outputs_path: Path) -> str:
    for line in test_outputs_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("EXPECTED = "):
            return json.loads(line.split("EXPECTED = ", 1)[1].strip())
    return ""


def validate_harbor_suite(
    harbor_dir: Path = Path("harbor_tasks"),
    harbor_py: Path = Path(".venv_harbor/Scripts/python.exe"),
) -> HarborSuiteValidationReport:
    manifest_path = harbor_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    docker_ok, docker_note = _check_docker_daemon()

    results: list[HarborPackageValidationResult] = []
    for entry in manifest.get("tasks", []):
        pkg_dir = harbor_dir / entry["package_dir"]
        details: list[str] = []

        missing = [rel for rel in REQUIRED_RELATIVE_FILES if not (pkg_dir / rel).exists()]
        structure_valid = len(missing) == 0
        if missing:
            details.append(f"Missing files: {missing}")

        schema_valid, schema_msg = _validate_toml_with_harbor(pkg_dir / "task.toml", harbor_py)
        if not schema_valid:
            details.append(f"Schema error: {schema_msg}")

        test_py = pkg_dir / "tests/test_outputs.py"
        expected = _extract_expected_from_test(test_py)

        # Ground-truth isolation: agent-visible files must not contain ground-truth line or solve.sh
        instr = (pkg_dir / "instruction.md").read_text(encoding="utf-8")
        env_df = (pkg_dir / "environment/Dockerfile").read_text(encoding="utf-8")
        gt_isolated = (
            "solve.sh" not in env_df
            and "test_outputs.py" not in env_df
            and "EXPECTED =" not in instr
            and "ground_truth" not in instr.lower()
        )
        if not gt_isolated:
            details.append("Ground-truth leakage detected in agent-visible files")

        oracle_passed = _run_verifier_pytest(test_py, expected) if structure_valid else False
        if not oracle_passed:
            details.append("Oracle positive check failed")

        # Negative test: deliberately wrong answer must be rejected
        wrong_ans = "__INVALID_WRONG_ANSWER_999999__"
        if expected.strip().lower() == wrong_ans.lower():
            wrong_ans = "__DIFFERENT_WRONG__"
        negative_rejected = (not _run_verifier_pytest(test_py, wrong_ans)) if structure_valid else False
        if not negative_rejected:
            details.append("Negative wrong-answer check was not rejected")

        passed = structure_valid and schema_valid and gt_isolated and oracle_passed and negative_rejected
        results.append(
            HarborPackageValidationResult(
                package_dir=entry["package_dir"],
                harbor_task_id=entry["harbor_task_id"],
                structure_valid=structure_valid,
                schema_valid=schema_valid,
                gt_isolated=gt_isolated,
                oracle_passed=oracle_passed,
                negative_rejected=negative_rejected,
                passed=passed,
                details=details,
            )
        )

    return HarborSuiteValidationReport(
        harbor_version=manifest.get("harbor_version", "0.25.0"),
        harbor_cli_available=harbor_py.exists(),
        docker_daemon_available=docker_ok,
        docker_status_note=docker_note,
        total_packages=len(results),
        passed_packages=sum(1 for r in results if r.passed),
        oracle_pass_count=sum(1 for r in results if r.oracle_passed),
        negative_reject_count=sum(1 for r in results if r.negative_rejected),
        results=results,
    )

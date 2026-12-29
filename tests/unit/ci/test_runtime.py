"""Ключ сборки для неизменяемого runtime User Profile."""

import json
import subprocess
import sys
from pathlib import Path


def run_cli(*args: str, data: dict) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/ci/runtime.py", *args],
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=False,
    )


def test_build_key_covers_context_bases_lock_and_args(tmp_path: Path) -> None:
    context = tmp_path / "context"
    context.mkdir()
    for path in ("Dockerfile", ".dockerignore", "uv.lock", "pyproject.toml"):
        (context / path).write_text("initial", encoding="utf-8")
    target = {
        "context": str(context),
        "contexts": {
            "python-base": "docker-image://python@sha256:" + "1" * 64,
            "uv-tool": "docker-image://uv@sha256:" + "2" * 64,
        },
        "args": {"APP_UID": "10001", "APP_GID": "10001"},
        "platforms": ["linux/amd64"],
        "target": "runtime",
    }

    def key() -> str:
        result = run_cli("inputs", data=target)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)["build_inputs_sha256"]

    original = key()
    assert len(original) == 64
    assert key() == original
    (context / "uv.lock").write_text("new lock", encoding="utf-8")
    changed_lock = key()
    assert changed_lock != original
    target["args"]["APP_UID"] = "12001"
    changed_uid = key()
    assert changed_uid != changed_lock
    target["contexts"]["uv-tool"] = "docker-image://uv@sha256:" + "3" * 64
    assert key() != changed_uid


def test_evidence_requires_a_complete_successful_attempt() -> None:
    jobs = [
        "Ruff Check",
        "Ruff Format",
        "Type Check",
        "Repository checks",
        "Unit tests",
        "Integration tests",
        "Coverage",
        "Dependency audit",
        "Secret scan",
        "Quality and tests",
        "Docker Build",
        "SAST (Semgrep)",
        "SCA (Trivy)",
        "Smoke tests",
        "Docker build and smoke test",
        "Publish pilot runtime",
        "Registry smoke",
    ]
    data = {
        "run_id": 120,
        "attempt": 2,
        "jobs": [
            {
                "name": job,
                "run_id": 120,
                "run_attempt": 2,
                "conclusion": "success",
            }
            for job in jobs
        ],
    }
    result = run_cli("check-jobs", data=data)
    assert result.returncode == 0, result.stderr
    assert set(json.loads(result.stdout)) == set(jobs)
    for result_code in ("skipped", "cancelled", "failure", None):
        data["jobs"][4]["conclusion"] = result_code
        assert run_cli("check-jobs", data=data).returncode != 0
    data["jobs"][4]["conclusion"] = "success"
    data["jobs"][4]["run_attempt"] = 1
    assert run_cli("check-jobs", data=data).returncode != 0
    data["jobs"].pop(4)
    assert run_cli("check-jobs", data=data).returncode != 0


def test_manifest_binds_verified_digest_to_trusted_push_and_inputs() -> None:
    repo = "yemeal/andruha-user-profile-service"
    image = "ghcr.io/yemeal/andruha-ci-user-profile-service@sha256:" + "a" * 64
    run = {
        "id": 120,
        "run_attempt": 2,
        "event": "push",
        "path": ".github/workflows/ci.yml",
        "head_branch": "dev",
        "head_sha": "1" * 40,
        "head_repository": {"full_name": repo},
        "run_started_at": "2026-12-29T04:23:00Z",
    }
    data = {
        "run": run,
        "source_tree": "2" * 40,
        "image": image,
        "build_inputs_sha256": "3" * 64,
        "build_run": {"id": 120, "attempt": 2},
    }
    result = run_cli("manifest", data=data)
    assert result.returncode == 0, result.stderr
    document = json.loads(result.stdout)
    assert document["schema_version"] == 1
    assert document["source_commit"] == run["head_sha"]
    assert document["image"] == image
    assert document["platform"] == "linux/amd64"
    assert document["repository"] == repo
    assert document["build_run"] == data["build_run"]
    assert document["verification_run"] == {"id": 120, "attempt": 2}
    assert document["verified_at"] == "2026-12-29T04:23:00Z"
    assert "SCA (Trivy)" in document["checks"]
    for change in (
        {"image": "ghcr.io/yemeal/andruha-ci-user-profile-service:latest"},
        {"image": image.replace("andruha-ci", "other")},
        {"build_inputs_sha256": "no-proof"},
        {"run": {**run, "event": "pull_request"}},
        {"run": {**run, "head_branch": "feat/untrusted"}},
        {"run": {**run, "path": ".github/workflows/other.yml"}},
        {"run": {**run, "head_repository": {"full_name": "other/repo"}}},
    ):
        assert run_cli("manifest", data={**data, **change}).returncode != 0

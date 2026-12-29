"""Ключ сборки и проверяемые метаданные пилотного образа User Profile."""

import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

PLATFORM = "linux/amd64"
POLICY = "service-ci-v2-pilot-1"
REPOSITORY = "yemeal/andruha-user-profile-service"
IMAGE = "ghcr.io/yemeal/andruha-ci-user-profile-service"
WORKFLOW = ".github/workflows/ci.yml"


def sha256(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def build_inputs(target: dict) -> dict:
    """Хешировать экспортированный контекст и параметры фактической цели Bake."""
    if target["platforms"] != [PLATFORM] or target["target"] != "runtime":
        raise ValueError("Expected the linux/amd64 runtime")
    contexts = target["contexts"]
    if set(contexts) != {"python-base", "uv-tool"} or not all(
        re.fullmatch(r"docker-image://[^@\s]+@sha256:[0-9a-f]{64}", ref)
        for ref in contexts.values()
    ):
        raise ValueError("Expected immutable base images")
    root = Path(target["context"])
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symlinks are unsupported in the pilot")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = (
                path.stat().st_mode & 0o777,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )
    inputs = {
        "context_sha256": sha256(files),
        "dockerfile_sha256": files["Dockerfile"][1],
        "lock_sha256": files["uv.lock"][1],
        "target": {**target, "context": "."},
        "policy_version": POLICY,
    }
    return {"build_inputs_sha256": sha256(inputs), "inputs": inputs}


REQUIRED_JOBS = (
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
)


def check_jobs(data: dict, required: tuple[str, ...] = REQUIRED_JOBS) -> list[str]:
    """Запретить пропуски, неоднозначные имена и смешивание попыток."""
    for name in required:
        jobs = [job for job in data["jobs"] if job["name"] == name]
        if (
            len(jobs) != 1
            or jobs[0]["conclusion"] != "success"
            or jobs[0]["run_id"] != data["run_id"]
            or jobs[0]["run_attempt"] != data["attempt"]
        ):
            raise ValueError(f"Missing or unsuccessful job in this attempt: {name}")
    return list(required)


def manifest(data: dict) -> dict:
    """Сформировать документ по метаданным GitHub и проверенному digest."""
    run = data["run"]
    if (
        run["head_repository"]["full_name"] != REPOSITORY
        or run["head_branch"] not in {"dev", "prod"}
        or run["event"] != "push"
        or run["path"] != WORKFLOW
        or not re.fullmatch(r"[a-f0-9]{40}", run["head_sha"])
        or not re.fullmatch(r"[a-f0-9]{40}", data["source_tree"])
        or not re.fullmatch(r"[a-f0-9]{64}", data["build_inputs_sha256"])
        or not re.fullmatch(re.escape(IMAGE) + r"@sha256:[a-f0-9]{64}", data["image"])
    ):
        raise ValueError("Invalid source, workflow or runtime")
    verification = {"id": run["id"], "attempt": run["run_attempt"]}
    for ref in (data["build_run"], verification):
        if set(ref) != {"id", "attempt"} or any(
            type(n) is not int or n <= 0 for n in ref.values()
        ):
            raise ValueError("Invalid run identity")
    # The start of this attempt is a conservative freshness bound for every scan.
    datetime.strptime(run["run_started_at"], "%Y-%m-%dT%H:%M:%SZ")
    return {
        "schema_version": 1,
        "service": "user-profile-service",
        "repository": REPOSITORY,
        "branch": run["head_branch"],
        "source_commit": run["head_sha"],
        "source_tree": data["source_tree"],
        "build_inputs_sha256": data["build_inputs_sha256"],
        "image": data["image"],
        "platform": PLATFORM,
        "build_run": data["build_run"],
        "verification_run": verification,
        "policy_version": POLICY,
        "checks": list(REQUIRED_JOBS),
        "verified_at": run["run_started_at"],
        "provenance": (
            f"https://github.com/{REPOSITORY}/actions/runs/{run['id']}"
            f"/attempts/{run['run_attempt']}"
        ),
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["inputs"]:
        print(json.dumps(build_inputs(json.load(sys.stdin)), sort_keys=True))
    elif sys.argv[1:] == ["check-jobs"]:
        print(json.dumps(check_jobs(json.load(sys.stdin))))
    elif sys.argv[1:] == ["manifest"]:
        print(json.dumps(manifest(json.load(sys.stdin)), sort_keys=True))
    else:
        sys.exit("Unknown command")

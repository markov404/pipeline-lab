"""Promote and deploy an existing image; --deploy-only performs a real rollback."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

from registry_setup import api, credentials
from smoke import check

ROOT = Path(__file__).resolve().parents[1]


def release(version, deploy_only=False):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit("Expected a semantic version, for example 1.0.0")
    os.chdir(ROOT)
    started = time.monotonic()
    steps = []
    child_env = os.environ.copy()
    child_env["APP_VERSION"] = version
    child_env["JFROG_CLI_HOME_DIR"] = str(ROOT / ".local" / "jfrog")
    child_env["JFROG_CLI_OFFER_CONFIG"] = "false"
    child_env["CI"] = "true"
    user, password = credentials()

    def run(*args, stdin=None):
        safe_args = ["--password=<redacted>" if a.startswith("--password=") else a for a in args]
        print("$", " ".join(safe_args), flush=True)
        result = subprocess.run(args, input=stdin, text=True, encoding="utf-8", errors="replace",
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=child_env)
        print(result.stdout, flush=True)
        steps.append({"command": safe_args, "exit_code": result.returncode, "output": result.stdout})
        if result.returncode:
            raise RuntimeError(f"Command failed: {safe_args}")

    evidence = {"version": version, "deploy_only": deploy_only,
                "started_at": datetime.now(timezone.utc).isoformat(), "steps": steps}
    try:
        if not deploy_only:
            for attempt in range(4):
                try:
                    run("docker", "--config", str(ROOT / ".local" / "docker"), "login", "localhost:8081",
                        "--username", user, "--password-stdin", stdin=password + "\n")
                    break
                except RuntimeError:
                    if attempt == 3 or "blocked due to recurrent request failures" not in steps[-1]["output"]:
                        raise
                    print("JCR temporary login lock: waiting eight seconds before retrying.", flush=True)
                    time.sleep(8)
            # This image must travel through the Artifactory remote cache.
            source = f"localhost:8081/docker/markov404/pipeline-lab:{version}"
            target = f"localhost:8081/docker-staging-local/pipeline-lab:{version}"
            run("docker", "--config", str(ROOT / ".local" / "docker"), "pull", source)
            run("docker", "tag", source, target)
            run("docker", "--config", str(ROOT / ".local" / "docker"), "push", target)
            cli = str(ROOT / ".tools" / ("jf.exe" if os.name == "nt" else "jf"))
            run(cli, "c", "add", "lab", "--url=http://127.0.0.1:8082",
                "--artifactory-url=http://127.0.0.1:8081/artifactory", f"--user={user}",
                f"--password={password}", "--interactive=false", "--overwrite=true")
            auth = ["--server-id=lab"]
            run(cli, "rt", "docker-promote", "pipeline-lab", "docker-staging-local",
                "docker-release-local", f"--source-tag={version}", f"--target-tag={version}",
                "--copy=true", *auth)
            run(cli, "rt", "s", f"docker-release-local/pipeline-lab/{version}/*", *auth)
            evidence["release_storage"] = api("GET", f"/api/storage/docker-release-local/pipeline-lab/{version}")
        run("docker", "--config", str(ROOT / ".local" / "docker"), "compose", "-p", "mentor-release",
            "-f", "docker-compose.deploy.yml", "pull")
        run("docker", "--config", str(ROOT / ".local" / "docker"), "compose", "-p", "mentor-release",
            "-f", "docker-compose.deploy.yml", "up", "-d", "--wait", "--wait-timeout", "120")
        check("http://127.0.0.1:8080", version)
        run("docker", "compose", "-p", "mentor-release", "-f", "docker-compose.deploy.yml", "ps")
        run(sys.executable, "scripts/smoke.py", "--base-url", "http://127.0.0.1:8080",
            "--expected-version", version)
        (ROOT / ".env").write_text(f"APP_VERSION={version}\n", encoding="ascii")
        evidence["success"] = True
    except Exception as error:
        evidence["success"] = False
        evidence["error"] = str(error)
        raise
    finally:
        evidence["duration_seconds"] = round(time.monotonic() - started, 3)
        out = ROOT / "report" / "evidence"
        out.mkdir(parents=True, exist_ok=True)
        action = "rollback" if deploy_only else "release"
        (out / f"{action}-{version}.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--deploy-only", action="store_true")
    args = parser.parse_args()
    release(args.version, args.deploy_only)

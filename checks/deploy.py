"""Preview or apply a verified non-production application release on the Desktop."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen

import deploy_agent

ROOT = Path.home() / "deployments/ai-hr-assistant"
PORTS = {"dev": 13003, "sit": 13002, "stg": 13001}
APPS = ("backend", "frontend")


def compose(stage, file, *args, capture=False):
    result = subprocess.run(
        ["docker", "compose", "-p", f"aihr-{stage}", "-f", "compose.yaml", "-f", file, *args],
        cwd=ROOT / stage, check=True, text=True, stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout


def check_route(stage):
    for _ in range(10):
        try:
            with urlopen(f"http://127.0.0.1:{PORTS[stage]}/api/auth/me", timeout=4):
                pass
        except HTTPError as error:
            if error.code == 401 and error.headers.get("X-AIHR-Proxy") == stage:
                return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError(f"{stage.upper()} anonymous identity check failed through Caddy")


def start(stage, file):
    compose(stage, file, "up", "-d", "--no-build", "--no-deps", "--pull", "never",
            "--wait", "--wait-timeout", "150", *APPS)
    check_route(stage)


def update(stage, tag, images, apply):
    if stage not in PORTS or not tag.startswith(stage + "-"):
        raise ValueError("Invalid deployment target")
    directory = ROOT / stage
    file = directory / "compose.override.yaml"
    original = file.read_text(encoding="utf-8")
    current = deploy_agent.running_images(stage)
    candidate = original
    for service in (*APPS, "db"):
        old = current.get(service)
        if not old or original.count(json.dumps(old)) != 1:
            raise RuntimeError(f"{stage.upper()} {service} stopped or config differs from running image")
        if old != images[service]:
            if service == "db":
                print("DB PINNED: database replacement requires separate review")
                continue
            print(f"{service}: {old[-12:]} -> {images[service][-12:]}")
            candidate = candidate.replace(json.dumps(old), json.dumps(images[service]))
    if candidate == original:
        print(f"{stage.upper()} APPLICATION CURRENT")
        return
    if not apply:
        print("PREVIEW ONLY")
        return
    failed = directory / ".failed-release"
    if failed.exists() and failed.read_text().strip() == tag:
        raise RuntimeError(f"{tag} previously failed. Inspect the service log before retrying.")
    check_route(stage)
    pending = directory / ".candidate.yaml"
    pending.write_text(candidate, encoding="utf-8")
    try:
        compose(stage, pending, "config", "--quiet")
        compose(stage, pending, "pull", *APPS)
        compose(stage, pending, "run", "--rm", "--no-deps", "-T", "--entrypoint", "alembic",
                "backend", "current", "--check-heads")
        if file.read_text(encoding="utf-8") != original:
            raise RuntimeError("Configuration changed during verification")
        if deploy_agent.running_images(stage) != current:
            raise RuntimeError("Running services changed during verification")
        (directory / ".previous.yaml").write_text(original, encoding="utf-8")
        try:
            start(stage, pending)
            os.replace(pending, file)
        except (OSError, RuntimeError, subprocess.CalledProcessError):
            failed.write_text(tag, encoding="utf-8")
            print(f"Deployment failed. Restoring previous {stage.upper()} images.", flush=True)
            start(stage, file)
            print("ROLLBACK HEALTHY")
            raise
        print(f"DEPLOYED {tag}")
    finally:
        pending.unlink(missing_ok=True)


def deploy(stage, apply):
    if stage not in PORTS:
        raise ValueError("Unsupported deployment environment")
    if not deploy_agent.running_images(stage):
        print(f"{stage.upper()} STOPPED. Skipping update.")
        return
    _, release = next(deploy_agent.latest([stage]))
    images = deploy_agent.verified_images(stage, release)
    print("Verified", release["tag_name"], flush=True)
    update(stage, release["tag_name"], images, apply)


def main(dev_only=False):
    parser = argparse.ArgumentParser(description=__doc__)
    if not dev_only:
        parser.add_argument("--env", choices=PORTS, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    stage = "dev" if dev_only else args.env
    import fcntl  # Deployment runs on Linux/WSL.
    try:
        with (ROOT / stage / ".deploy.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            deploy(stage, args.apply)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"{stage.upper()} update stopped: {exc}")


if __name__ == "__main__":
    main()

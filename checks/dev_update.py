"""Preview or apply a verified DEV application release on the Desktop."""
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

DEV = Path.home() / "deployments/ai-hr-assistant/dev"
APPS = ("backend", "frontend")


def compose(file, *args, capture=False):
    result = subprocess.run(
        ["docker", "compose", "-p", "aihr-dev", "-f", "compose.yaml", "-f", file, *args],
        cwd=DEV, check=True, text=True, stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout


def check_route():
    for _ in range(10):
        try:
            with urlopen("http://127.0.0.1:13003/api/auth/me", timeout=4):
                pass
        except HTTPError as error:
            if error.code == 401 and error.headers.get("X-AIHR-Proxy") == "dev":
                return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError("DEV anonymous identity check failed through Caddy")


def start(file):
    compose(file, "up", "-d", "--no-build", "--no-deps", "--pull", "never",
            "--wait", "--wait-timeout", "150", *APPS)
    check_route()


def update(tag, images, apply):
    file = DEV / "compose.override.yaml"
    original = file.read_text(encoding="utf-8")
    current = deploy_agent.running_images("dev")
    candidate = original
    for service in (*APPS, "db"):
        old = current.get(service)
        if not old or original.count(json.dumps(old)) != 1:
            raise RuntimeError(f"DEV {service} stopped or config differs from running image")
        if old != images[service]:
            if service == "db":
                print("DB PINNED: database replacement requires separate review")
                continue
            print(f"{service}: {old[-12:]} -> {images[service][-12:]}")
            candidate = candidate.replace(json.dumps(old), json.dumps(images[service]))
    if candidate == original:
        print("DEV APPLICATION CURRENT")
        return
    if not apply:
        print("PREVIEW ONLY")
        return
    failed = DEV / ".failed-release"
    if failed.exists() and failed.read_text().strip() == tag:
        raise RuntimeError(f"{tag} previously failed. Inspect the service log before retrying.")
    check_route()
    pending = DEV / ".candidate.yaml"
    pending.write_text(candidate, encoding="utf-8")
    try:
        compose(pending, "config", "--quiet")
        compose(pending, "pull", *APPS)
        compose(pending, "run", "--rm", "--no-deps", "-T", "--entrypoint", "alembic",
                "backend", "current", "--check-heads")
        if file.read_text(encoding="utf-8") != original:
            raise RuntimeError("Configuration changed during verification")
        (DEV / ".previous.yaml").write_text(original, encoding="utf-8")
        try:
            start(pending)
            os.replace(pending, file)
        except (OSError, RuntimeError, subprocess.CalledProcessError):
            failed.write_text(tag, encoding="utf-8")
            print("Deployment failed. Restoring previous DEV images.", flush=True)
            start(file)
            print("ROLLBACK HEALTHY")
            raise
        print(f"DEPLOYED {tag}")
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    import fcntl  # Deployment runs on Linux/WSL.
    with (DEV / ".deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _, release = next(deploy_agent.latest(["dev"]))
        images = deploy_agent.verified_images("dev", release)
        print("Verified", release["tag_name"], flush=True)
        update(release["tag_name"], images, args.apply)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"DEV update stopped: {exc}")

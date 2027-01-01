"""Explicit, local PROD deployment. Only Caddy's 13010 listener changes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import urlopen

import deploy_agent

ROOT = Path.home() / "deployments/ai-hr-assistant"
CADDY = ROOT / "proxy/config/Caddyfile"
AGENT = ROOT / "agent"
HOSTS = {"legacy": "aihr-prod-frontend-1", "green": "prod-green-web", "blue": "prod-blue-web"}


def run(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def proxy(*args):
    return run("compose", "-f", str(ROOT / "proxy/compose.yaml"), "exec", "-T", "proxy", *args)


def route(slot):
    header = "" if slot == "legacy" else f"header X-AIHR-Slot {slot}\n\t"
    return f"{header}reverse_proxy {HOSTS[slot]}:3000"


def probe(slot):
    for path, status in (("/", 200), ("/api/auth/me", 401)):
        url = f"http://127.0.0.1:13010{path}"
        try:
            response = urlopen(url, timeout=8)
        except HTTPError as error:
            response = error
        with response:
            if (response.status != status or response.url != url
                    or response.headers.get("X-AIHR-Proxy") != "caddy"
                    or response.headers.get("X-AIHR-Slot", "legacy") != slot):
                raise RuntimeError(f"Unexpected Caddy response for {slot} {path}")


def active(config):
    matches = [slot for slot in HOSTS if config.count(route(slot)) == 1]
    if len(matches) != 1:
        raise ValueError("Unrecognized PROD route")
    return matches[0]


def state(slot):
    return AGENT / f".{slot}.json"


def slot_images(slot, images):
    return {f"aihr-prod-{slot}-{service}-1": images[service]
            for service in ("frontend", "backend")}


def slot_names(slot, recorded):
    # Old slots must stay eligible for rollback until prepared again.
    for services in (("frontend", "backend"), ("web", "api")):
        names = [f"aihr-prod-{slot}-{service}-1" for service in services]
        if set(recorded) == set(names):
            return names
    raise ValueError(f"Unexpected container names for {slot}")


def healthy(slot):
    if slot == "legacy":
        names = ["aihr-prod-frontend-1", "aihr-prod-backend-1"]
        expected = None
    else:
        expected = json.loads(state(slot).read_text())
        names = slot_names(slot, expected["images"])
    for name in names:
        result = run("inspect", "--format", "{{.State.Health.Status}} {{.Config.Image}}", name)
        health, image = result.split()
        if health != "healthy" or (expected and image != expected["images"][name]):
            raise RuntimeError(f"Unexpected image or health for {name}")
    proxy("wget", "-q", "-T", "8", "-O", "/dev/null", f"http://{HOSTS[slot]}:3000/")


def prepare(current, tag):
    _, release = next(deploy_agent.latest(["prod"]))
    if release["tag_name"] != tag:
        raise ValueError("Expected the latest PROD tag. Review the release again.")
    images = deploy_agent.verified_images("prod", release)
    target = "blue" if current == "green" else "green"
    project = f"aihr-prod-{target}"
    env = dict(os.environ, SLOT=target, BACKEND_IMAGE=images["backend"], FRONTEND_IMAGE=images["frontend"])

    def compose(*args):
        subprocess.run(["docker", "compose", "-p", project, "-f", str(AGENT / "slot.yaml"), *args],
                       env=env, check=True)

    probe(current)
    compose("pull")
    compose("run", "--rm", "--no-deps", "-T", "api", "alembic", "current", "--check-heads")
    if active(CADDY.read_text()) != current:
        raise RuntimeError("Route changed during preparation")
    state(target).unlink(missing_ok=True)
    compose("up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "180")
    record = {"tag": tag, "images": slot_images(target, images)}
    state(target).write_text(json.dumps(record))
    healthy(target)
    print(f"READY {target} {tag}. Still serving {current}. DB pinned.")


def reload_config(config):
    temp = CADDY.with_suffix(".pending")
    temp.write_text(config, encoding="utf-8", newline="\n")
    os.replace(temp, CADDY)
    proxy("caddy", "reload", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile")


def switch(original, target):
    current = active(original)
    if target == current:
        probe(current)
        return
    healthy(target)
    if CADDY.read_text() != original:
        raise RuntimeError("Caddyfile changed")
    try:
        reload_config(original.replace(route(current), route(target), 1))
        probe(target)
    except (Exception, KeyboardInterrupt):
        print(f"Restoring {current}", file=sys.stderr)
        reload_config(original)
        probe(current)
        raise
    print(f"ACTIVE {target}. Previous slot: {current}")


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--prepare", metavar="PROD_TAG")
    actions.add_argument("--switch", choices=HOSTS)
    args = parser.parse_args()
    with (AGENT / ".prod.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = CADDY.read_text()
        current = active(config)
        print("Configured slot:", current)
        for slot in ("green", "blue"):
            if state(slot).exists():
                print(slot, json.loads(state(slot).read_text())["tag"])
        if args.prepare:
            prepare(current, args.prepare)
        elif args.switch:
            switch(config, args.switch)
        else:
            probe(current)
            print("Caddy route healthy on port 13010")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"PROD deployment stopped: {exc}")

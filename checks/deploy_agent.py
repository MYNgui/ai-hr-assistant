"""Check published releases and optionally cache their images without restarting services."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from urllib.request import urlopen

REPO = "MYNgui/ai-hr-assistant"
API = f"https://api.github.com/repos/{REPO}"
STAGES = ("dev", "sit", "stg", "prod")
SERVICES = ("frontend", "backend", "db")


def download(url):
    with urlopen(url, timeout=25) as response:
        return response.read()


def latest(stages):
    pending = set(stages)
    for page in range(1, 6):
        releases = json.loads(download(f"{API}/releases?per_page=100&page={page}"))
        for release in releases:
            tag = release["tag_name"]
            stage = tag.split("-")[0]
            if release["draft"] or stage not in pending:
                continue
            if not re.fullmatch(r"(dev|sit|stg|prod)-[1-9][0-9]*-[1-9][0-9]*", tag):
                continue
            pending.remove(stage)
            yield stage, release
        if not pending or len(releases) < 100:
            break
    if pending:
        raise ValueError("No published release in last 500 entries for " + ", ".join(sorted(pending)))


def verified_images(stage, release):
    tag = release["tag_name"]
    prefix, run_id, attempt = tag.split("-")
    if prefix != stage or release["prerelease"] != (stage != "prod"):
        raise ValueError("Release environment mismatch")
    filename = f"{stage}-manifest.json"
    assets = [a for a in release["assets"] if a["name"] == filename]
    if len(assets) != 1:
        raise ValueError("Missing or ambiguous manifest")
    raw = download(f"https://github.com/{REPO}/releases/download/{tag}/{filename}")
    if assets[0]["digest"] != "sha256:" + hashlib.sha256(raw).hexdigest():
        raise ValueError("Manifest checksum mismatch")
    data = json.loads(raw)
    if (data["schema"] != 1 or data["environment"] != stage or data["repository"] != REPO.lower()
            or data["run_id"] != run_id or not 1 <= int(data["attempt"]) <= int(attempt)
            or data["commit"] != release["target_commitish"]
            or not all(re.fullmatch("[0-9a-f]{40}", data[key]) for key in ("commit", "tree"))):
        raise ValueError("Manifest metadata mismatch")
    images = data["images"]
    if not isinstance(images, dict) or set(images) != set(SERVICES):
        raise ValueError("Expected exactly three services")
    for service, image in images.items():
        expected = f"ghcr.io/{REPO.lower()}-{service}@sha256:"
        if not re.fullmatch(re.escape(expected) + "[0-9a-f]{64}", image):
            raise ValueError(f"Unexpected image for {service}")
    run = json.loads(download(f"{API}/actions/runs/{run_id}/attempts/{attempt}"))
    if (run["conclusion"] != "success" or run["head_branch"] != f"release_{stage}"
            or run["head_sha"] != data["commit"] or run["path"] != f".github/workflows/deploy-{stage}.yml"
            or run["event"] not in ("workflow_dispatch", "push")
            or (stage == "prod" and run["event"] != "workflow_dispatch")):
        raise ValueError("No matching successful deployment workflow")
    return images


def running_images(stage):
    ids = subprocess.check_output([
        "docker", "ps", "--quiet", "--filter", f"label=com.docker.compose.project=aihr-{stage}",
    ], text=True).split()
    if not ids:
        return {}
    fmt = '{{index .Config.Labels "com.docker.compose.service"}} {{.Config.Image}}'
    lines = subprocess.check_output(["docker", "inspect", "--format", fmt, *ids], text=True)
    return dict(line.split(" ", 1) for line in lines.splitlines())


def compare(stage, images, pull=False):
    current = running_images(stage)
    for service in SERVICES:
        image = images[service]
        if current.get(service) == image:
            print(f"  {service}: CURRENT")
            continue
        status = "UPDATE AVAILABLE" if service in current else "NOT RUNNING"
        print(f"  {service}: {status} -> {image.split('@')[1][:19]}", flush=True)
        if pull:
            cached = subprocess.run(["docker", "image", "inspect", image],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if cached.returncode:
                subprocess.run(["docker", "pull", image], check=True)
            print(f"  {service}: CACHED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=STAGES, help="Select a single environment")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="Verify remote releases without Docker")
    mode.add_argument("--pull", action="store_true", help="Cache images for one environment")
    args = parser.parse_args()
    if args.pull and not args.env:
        parser.error("--pull requires an explicit --env")
    stages = [args.env] if args.env else STAGES
    for stage, release in latest(stages):
        images = verified_images(stage, release)
        print(f"{stage.upper()} {release['tag_name']} {release['target_commitish'][:8]} VERIFIED", flush=True)
        if args.list:
            for service in SERVICES:
                print(f"  {service}: {images[service]}")
        else:
            compare(stage, images, args.pull)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Release check failed: {exc}")

"""Publish verified DEV images and test matching release images by digest."""
import os
import re
import subprocess
import time
from pathlib import Path

from verify import verify

SERVICES = ("frontend", "backend", "db")


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def image_tags(repository, tree):
    prefix = "ghcr.io/" + repository.lower()
    return {service: f"{prefix}-{service}:tree-{tree}" for service in SERVICES}


def pinned(tag, manifest):
    digest = re.search(r"^Digest:\s+(sha256:[0-9a-f]{64})$", manifest, re.MULTILINE)
    if not digest:
        raise ValueError(f"No manifest digest for {tag}")
    return tag.split(":")[0] + "@" + digest[1]


def push_image(tag):
    """Retry a late GHCR denial using the same verified local image."""
    delays = (10, 30)
    for attempt in range(len(delays) + 1):
        print(f"Pushing {tag} (attempt {attempt + 1})", flush=True)
        result = subprocess.run(["docker", "push", tag], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        print(result.stdout, flush=True)
        if result.returncode == 0:
            return
        # A newly created package can have layers but no tagged manifest.
        progress = re.search(r": (Pushed|Layer already exists|Mounted from )", result.stdout)
        denied = re.search(r"^(?:error from registry: )?denied\s*$", result.stdout, re.MULTILINE)
        if not progress or not denied or attempt == len(delays):
            result.check_returncode()
        delay = delays[attempt]
        print(f"::warning::GHCR denied {tag} after layer progress. Retrying in {delay}s.", flush=True)
        time.sleep(delay)


def release(branch, tags):
    if branch == "refs/heads/release_dev":
        verify(images=tags)
        for tag in tags.values():
            push_image(tag)
    elif branch not in ("refs/heads/release_sit", "refs/heads/release_stg", "refs/heads/release_prod"):
        raise ValueError("Expected a release branch")

    images = {service: pinned(tag, output("docker", "buildx", "imagetools", "inspect", tag))
              for service, tag in tags.items()}
    if branch != "refs/heads/release_dev":
        for image in images.values():
            subprocess.run(["docker", "pull", image], check=True)
        verify(images=images, prebuilt=True)
    return images


def main():
    env = os.environ
    token = env.pop("GHCR_TOKEN")
    if env["GITHUB_EVENT_NAME"] not in ("push", "workflow_dispatch"):
        raise ValueError("Registry access requires a release workflow")
    tree = output("git", "rev-parse", "HEAD^{tree}")
    tags = image_tags(env["GITHUB_REPOSITORY"], tree)
    subprocess.run(["docker", "login", "ghcr.io", "-u", env["GITHUB_ACTOR"], "--password-stdin"],
                   input=token, text=True, check=True)
    try:
        images = release(env["GITHUB_REF"], tags)
    finally:
        subprocess.run(["docker", "logout", "ghcr.io"], check=True)
    with Path(env["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        print(f"### Verified images for tree `{tree}`\n", file=summary)
        for service, image in images.items():
            print(f"- {service} `{image}`", file=summary)


if __name__ == "__main__":
    main()

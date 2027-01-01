"""Preview or remove unreferenced AI HR Assistant GHCR images on the deployment host."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.home() / "deployments/ai-hr-assistant"
STAGES = ("dev", "sit", "stg", "prod")
REF = re.compile(r"ghcr\.io/myngui/ai-hr-assistant-(frontend|backend|db)@sha256:[a-f0-9]{64}")


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def protected_refs():
    protected = set()
    for stage in STAGES:
        folder = ROOT / stage
        active = docker("compose", "--project-directory", str(folder), "config", "--images")
        records = [(folder, active)]
        for filename in (".previous.yaml", ".candidate.yaml"):
            path = folder / filename
            if path.exists():
                records.append((path, path.read_text()))
        for path, data in records:
            refs = list(REF.finditer(data))
            if {m[1] for m in refs} != {"frontend", "backend", "db"}:
                raise ValueError(f"Missing pinned images in {path}")
            protected.update(m[0] for m in refs)
    for color in ("blue", "green"):
        path = ROOT / "agent" / f".{color}.json"
        if path.exists():
            images = json.loads(path.read_text())["images"]
            refs = list(images.values())
            if len(refs) != 2 or not all(REF.fullmatch(ref) for ref in refs):
                raise ValueError(f"Unexpected slot record: {path}")
            protected.update(refs)
    return protected


def container_images():
    ids = docker("ps", "-aq", "--no-trunc").split()
    if not ids:
        raise RuntimeError("No containers found. Confirm the Docker context.")
    lines = docker("container", "inspect", "--format", "{{.Image}} {{.Config.Image}}", *ids)
    return set(lines.split())


def eligible(image, used, protected):
    refs = image.get("RepoDigests") or []
    # Docker Desktop may repeat a digest reference in RepoTags.
    if len(refs) != 1 or not REF.fullmatch(refs[0]) or set(image.get("RepoTags") or []) - set(refs):
        return False
    return image["Id"] not in used and refs[0] not in used and refs[0] not in protected


def inspect_image(ref):
    return json.loads(docker("image", "inspect", ref))[0]


def maintain(apply):
    protected = protected_refs()
    used = container_images()
    refs = docker("image", "ls", "--digests", "--no-trunc", "--format",
                  "{{.Repository}}@{{.Digest}}").splitlines()
    candidates = []
    for ref in sorted(set(refs)):
        if not REF.fullmatch(ref):
            continue
        image = inspect_image(ref)
        if eligible(image, used, protected) and image["RepoDigests"] == [ref]:
            candidates.append(ref)
            print("CANDIDATE", ref, flush=True)
    print(f"{len(candidates)} unused project images", flush=True)
    if not apply:
        print("PREVIEW ONLY")
        return
    for ref in candidates:
        if not eligible(inspect_image(ref), container_images(), protected_refs()):
            print("SKIP", ref)
            continue
        print(docker("image", "rm", "--no-prune", ref))


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with ExitStack() as locks:
        files = [ROOT / "agent" / ".prod.lock"]
        files.extend(ROOT / stage / ".deploy.lock" for stage in STAGES if stage != "prod")
        for path in files:
            handle = locks.enter_context(path.open("a"))
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print(docker("system", "df"), flush=True)
        maintain(args.apply)
        if args.apply:
            print(docker("system", "df"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Storage maintenance stopped: {exc}")

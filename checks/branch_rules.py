"""Validate the source and destination of a release branch pull request."""

import json
import os
import re
import sys
from pathlib import Path

RELEASES = ("release_dev", "release_sit", "release_stg", "release_prod")
TOPIC = re.compile(r"(feature|bugfix|chore|refactor|docs|test|hotfix)/[1-9][0-9]*-[a-z0-9]+(?:-[a-z0-9]+)*")


def validate(source: str, target: str, same_repo: bool) -> None:
    if target not in RELEASES:
        raise ValueError("Unknown release target.")
    if source in RELEASES:
        if not same_repo or abs(RELEASES.index(source) - RELEASES.index(target)) != 1:
            raise ValueError("Only adjacent release branches in this repository can sync.")
        return

    match = TOPIC.fullmatch(source)
    if not match:
        raise ValueError("Use type/issue-number-short-description. See docs/development-workflow.md.")
    if match[1] == "hotfix":
        if not same_repo or target != "release_prod":
            raise ValueError("Hotfixes must come from this repository and target release_prod.")
    elif target != "release_dev":
        raise ValueError("Topic branches must target release_dev.")


if __name__ == "__main__":
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))["pull_request"]
    head, base = pr["head"], pr["base"]
    try:
        validate(head["ref"], base["ref"], (head["repo"] or {}).get("id") == base["repo"]["id"])
    except ValueError as error:
        sys.exit(f"::error::{error}")
    print("Pull request direction accepted.")

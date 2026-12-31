"""Initialize an isolated non-production Compose directory once."""
import argparse
import json
import secrets
from pathlib import Path

from deploy_agent import latest, verified_images

STAGES = ("dev", "sit", "stg")


def initialize(root, stage, template, images):
    if stage not in STAGES:
        raise ValueError("Only dev, sit and stg can be initialized")
    target = root / stage
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    if target.is_symlink() or any(target.iterdir()):
        raise ValueError(f"Expected an empty directory at {target}. Existing files preserved.")
    settings = {
        "COMPOSE_PROJECT_NAME": f"aihr-{stage}",
        "POSTGRES_USER": "hr_app",
        "POSTGRES_DB": "hr",
        "POSTGRES_PORT": "55432",
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "JWT_SECRET": secrets.token_hex(32),
        "COOKIE_SECURE": "false",
        "AI_PROVIDER": "demo",
        "OPENAI_API_KEY": "",
    }
    accounts = {f"DEMO_{role}_PASSWORD": secrets.token_urlsafe(18)
                for role in ("ADMIN", "HR", "EMPLOYEE")}
    for name, values in ((".env", settings), (".env.demo", accounts)):
        path = target / name
        with path.open("x", encoding="ascii") as file:
            path.chmod(0o600)
            file.writelines(f"{key}={value}\n" for key, value in values.items())
    (target / "compose.yaml").write_text(template, encoding="utf-8")
    # Compose reset directives remove local build contexts and all host ports.
    lines = ["services:"]
    for service in ("db", "backend", "frontend"):
        lines.extend([f"  {service}:", "    build: !reset null", "    ports: !reset []",
                      f"    image: {json.dumps(images[service])}", "    restart: unless-stopped"])
    lines.extend(["    networks:", "      default: {}", "      edge:",
                  f"        aliases: [{stage}-web]", "networks:", "  edge:",
                  "    external: true", f"    name: aihr-prod-proxy_{stage}"])
    (target / "compose.override.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    stage = parser.parse_args().stage
    root = Path.home() / "deployments" / "ai-hr-assistant"
    template = Path(__file__).with_name("compose.yaml").read_text(encoding="utf-8")
    _, release = next(latest([stage]))
    initialize(root, stage, template, verified_images(stage, release))
    print(f"Initialized {root / stage} using {release['tag_name']}. Containers are still stopped.")

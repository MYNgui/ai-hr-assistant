"""Build, migrate and exercise a disposable stack without using local .env files."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def verify(screenshots=False, *, images=None, prebuilt=False):
    project = "aihr-check-" + secrets.token_hex(6)
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / "check.env"
        settings = dict(POSTGRES_USER="hr_check", POSTGRES_DB="hr_check", POSTGRES_PORT="5432",
                        POSTGRES_PASSWORD=secrets.token_hex(32), JWT_SECRET=secrets.token_hex(32),
                        COOKIE_SECURE="false", AI_PROVIDER="demo", OPENAI_API_KEY="")
        config.write_text("".join(f"{k}={v}\n" for k, v in settings.items()), encoding="ascii")
        env = dict(os.environ, **settings, HR_ENV_FILE=config.as_posix())
        command = ["docker", "compose", "-p", project, "--env-file", str(config),
                   "-f", "compose.yaml", "-f", "checks/compose.yaml"]
        if images:
            override = Path(directory) / "images.json"
            override.write_text(json.dumps({"services": {
                service: {"image": image} for service, image in images.items()
            }}), encoding="utf-8")
            command.extend(["-f", str(override)])

        def compose(*args, **kwargs):
            return subprocess.run([*command, *args], cwd=ROOT, env=env, text=True,
                                  check=True, **kwargs)

        print(f"Starting isolated stack {project}", flush=True)
        try:
            if prebuilt:
                if not images:
                    raise ValueError("Expected prebuilt images")
                compose("up", "--no-build", "--pull", "never", "--wait", "-d")
            elif images:
                compose("up", "--build", "--pull", "never", "--wait", "-d")
            else:
                compose("up", "--build", "--wait", "-d")
            compose("exec", "-T", "backend", "alembic", "check")
            compose("run", "--rm", "--no-deps", "--user", "0", "-T", "backend",
                    "sh", "-ec", "pip install -q --no-cache-dir -r requirements-dev.txt && "
                    "python -m pytest -q -s -p no:cacheprovider")
            compose("exec", "-T", "backend", "python", "-m", "app.seed")
            passwords = {"DEMO_" + role + "_PASSWORD": secrets.token_urlsafe(20)
                         for role in ("HR", "EMPLOYEE", "ADMIN")}
            compose("exec", "-T", "backend", "python", "-m", "app.seed_users",
                    input="".join(f"{k}={v}\n" for k, v in passwords.items()))
            address = compose("port", "frontend", "3000", stdout=subprocess.PIPE).stdout.strip()
            if not address.startswith("127.0.0.1:"):
                raise RuntimeError("Expected a loopback-only verification port")
            subprocess.run(["node", "checks/demo.mjs", "http://" + address], cwd=ROOT, check=True,
                           env=dict(os.environ, **passwords, CAPTURE="1" if screenshots else "0",
                                    EXPECTED_BUILD="" if prebuilt else os.getenv("GITHUB_SHA", "local")[:8]))
        finally:
            # The name is random and never taken from a user-supplied project or .env.
            cleanup = [] if images else ["--rmi", "local"]
            compose("down", "--volumes", *cleanup)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", action="store_true", help="Replace the README screenshots")
    verify(parser.parse_args().screenshots)

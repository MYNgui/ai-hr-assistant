"""Create and restore-test local PostgreSQL archives on the WSL deployment host."""
import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time

SOURCE = "aihr-prod-db-1"
ROOT = Path.home() / "deployments/ai-hr-assistant/backups/prod"
KEEP = 7
ARCHIVE = "database.dump"
CHECKSUM = "database.sha256"
PATTERN = re.compile(r"auto-[0-9]{8}T[0-9]{12}Z")


def docker(*args, **kwargs):
    return subprocess.run(["docker", *args], check=True, **kwargs)


def output(*args, **kwargs):
    return docker(*args, stdout=subprocess.PIPE, text=True, **kwargs).stdout.strip()


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archives():
    return sorted(path for path in ROOT.iterdir() if PATTERN.fullmatch(path.name)
                  and not path.is_symlink() and path.is_dir()
                  and all((path / name).is_file() and not (path / name).is_symlink()
                          for name in (ARCHIVE, CHECKSUM)))


def rotate():
    for path in archives()[:-KEEP]:
        if {item.name for item in path.iterdir()} == {ARCHIVE, CHECKSUM}:
            (path / ARCHIVE).unlink()
            (path / CHECKSUM).unlink()
            path.rmdir()
            print("Expired", path.name)


def dump(path):
    with path.open("xb") as stream:
        docker("exec", SOURCE, "sh", "-ec",
               'exec pg_dump -Fc --no-password -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
               stdout=stream)
        stream.flush()
        os.fsync(stream.fileno())


def restore_test(path):
    # Use the exact local pgvector image, with a fresh anonymous volume and no network.
    image = output("inspect", "--type", "container", "--format", "{{.Image}}", SOURCE)
    container = output("run", "--detach", "--rm", "--network", "none", "--pull", "never",
                       "--name", "aihr-restore-" + secrets.token_hex(8),
                       "-e", "POSTGRES_PASSWORD", image,
                       env=dict(os.environ, POSTGRES_PASSWORD=secrets.token_hex(32)))
    try:
        for _ in range(60):
            ready = subprocess.run(["docker", "exec", container, "pg_isready", "-q",
                                    "-h", "127.0.0.1", "-U", "postgres"], timeout=8)
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Temporary PostgreSQL did not become ready")

        with path.open("rb") as archive:
            docker("exec", "-i", container, "pg_restore", "--exit-on-error", "--no-owner",
                   "--no-privileges", "-U", "postgres", "-d", "postgres", stdin=archive)
        sql = """SELECT EXISTS (SELECT FROM public.alembic_version)
            AND EXISTS (SELECT FROM pg_extension WHERE extname = 'vector');
            SELECT count(*) FROM public.employees;
            SELECT count(*) FROM public.users;
            SELECT count(*) FROM public.leave_requests;
            SELECT count(*) FROM public.policy_passages;"""
        results = output("exec", container, "psql", "-XAt", "-v", "ON_ERROR_STOP=1",
                         "-U", "postgres", "-d", "postgres", "-c", sql).splitlines()
        if len(results) != 5 or results[0] != "t":
            raise RuntimeError("Missing migration revision or vector extension")
        print("RESTORE OK: employees, users, leave requests, policy passages:", *results[1:])
    finally:
        docker("rm", "-f", "-v", container, stdout=subprocess.DEVNULL)


def verify(directory):
    path = directory / ARCHIVE
    if checksum(path) != (directory / CHECKSUM).read_text().strip():
        raise ValueError("Backup checksum mismatch")
    restore_test(path)


def backup():
    name = datetime.now(timezone.utc).strftime("auto-%Y%m%dT%H%M%S%fZ")
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".pending-") as tmp:
        pending = Path(tmp)
        dump(pending / ARCHIVE)
        (pending / CHECKSUM).write_text(checksum(pending / ARCHIVE) + "\n")
        verify(pending)
        pending.rename(ROOT / name)
    print("BACKUP VERIFIED", ROOT / name)
    rotate()


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--backup", action="store_true")
    mode.add_argument("--verify", metavar="LATEST_OR_NAME", help="latest or a saved auto-* directory name")
    mode.add_argument("--list", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (ROOT / ".backup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.backup:
            backup()
        elif args.list:
            for path in archives():
                print(path.name, (path / ARCHIVE).stat().st_size, "bytes")
        else:
            saved = archives()
            if not saved:
                raise ValueError("No automated backups found")
            path = saved[-1] if args.verify == "latest" else ROOT / args.verify
            if path not in saved:
                raise ValueError("Unknown backup")
            verify(path)
            print("VERIFIED", path.name)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Backup task failed: {exc}")

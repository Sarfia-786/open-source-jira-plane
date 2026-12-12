#!/usr/bin/env python3
"""Install Plane or take and restore a cold backup using local Docker Compose."""

import argparse
import fcntl
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
KEY_BYTES = {
    "SECRET_KEY": 32,
    "POSTGRES_PASSWORD": 32,
    "REDIS_PASSWORD": 32,
    "AWS_ACCESS_KEY_ID": 10,
    "AWS_SECRET_ACCESS_KEY": 20,
}
FILES = ("plane.env", "volumes.tar.gz")
HELPER = "python:3.11-slim-bookworm"


def validate(config):
    expected = set(KEY_BYTES) | {"PLANE_MODE", "PLANE_PORT", "WEB_URL", "ARCH"}
    if set(config) != expected or config["PLANE_MODE"] not in ("aio", "docker-compose"):
        raise ValueError("Unexpected or incomplete plane.env")
    if config["ARCH"] != platform.machine():
        raise ValueError("Physical backups require the original CPU architecture")
    if not config["PLANE_PORT"].isdigit() or not 1 <= int(config["PLANE_PORT"]) <= 65535:
        raise ValueError("Expected a port between 1 and 65535")
    url = config["WEB_URL"]
    if not re.fullmatch(r"https?://[a-zA-Z0-9.-]+(:[0-9]+)?", url) or urlsplit(url).port == 0:
        raise ValueError("Use an HTTP(S) origin without a path, e.g. https://plane.example.org")
    if len(config["AWS_ACCESS_KEY_ID"]) > 20 or len(config["AWS_SECRET_ACCESS_KEY"]) > 40:
        raise ValueError("MinIO credentials exceed S3 key lengths")
    for key in KEY_BYTES:
        if not re.fullmatch(r"[a-zA-Z0-9]{20,128}", config[key]):
            raise ValueError(f"Expected an alphanumeric {key} of at least 20 characters")


def configure(home, args):
    path = home / "plane.env"
    if path.exists():
        config = dict(line.split("=", 1) for line in path.read_text().splitlines())
        validate(config)
        if args.command == "up" and (args.url or args.port or args.aio):
            raise ValueError("Already initialized. Reuse 'up' without installation flags")
        if not (home / "data").is_dir():
            raise ValueError("Data mount missing. Check your filesystem before starting")
        return config
    if args.command != "up" or home.exists():
        raise ValueError("Expected an installed instance or a new, unused PLANE_HOME for installation")
    port = args.port or "8080"
    config = {
        "PLANE_MODE": "aio" if args.aio else "docker-compose",
        "PLANE_PORT": port,
        "WEB_URL": args.url or f"http://localhost:{port}",
        "ARCH": platform.machine(),
        **{key: secrets.token_hex(size) for key, size in KEY_BYTES.items()},
    }
    validate(config)
    home.mkdir(mode=0o700)
    (home / "data").mkdir()
    with path.open("x") as stream:
        for key, value in config.items():
            stream.write(f"{key}={value}\n")
    return config


def compose(home, config, *args, capture=False):
    project = "plane-" + hashlib.sha256(os.fsencode(home)).hexdigest()[:12]
    manifest = HERE / config["PLANE_MODE"] / "compose.yaml"
    env = {
        **os.environ,
        **config,
        "PLANE_DATA": str(home / "data"),
        "PLANE_SCHEME": urlsplit(config["WEB_URL"]).scheme,
    }
    return subprocess.run(
        ["docker", "compose", "--env-file", "/dev/null", "-p", project, "-f", str(manifest), *args],
        env=env,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def transfer(operation, home, archive):
    # Keep client-side files owned by the operator. Only the isolated helper needs
    # permission to read and restore the service UIDs on a rootful Docker volume.
    writing = operation == "backup"
    mount = f"type=bind,src={home / 'data'},dst=/data" + (",readonly" if writing else "")
    with archive.open("xb" if writing else "rb") as stream:
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network",
                "none",
                "--mount",
                mount,
                "--mount",
                f"type=bind,src={HERE / 'snapshot.py'},dst=/snapshot.py,readonly",
                HELPER,
                "python",
                "/snapshot.py",
                operation,
                "/data",
            ],
            stdin=subprocess.DEVNULL if writing else stream,
            stdout=stream if writing else None,
            check=True,
        )


def checksums(directory):
    result = {}
    for name in FILES:
        digest = hashlib.sha256()
        with (directory / name).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        result[name] = digest.hexdigest()
    return result


def backup(home, config, destination):
    if destination.exists() or home in destination.parents:
        raise ValueError("Choose an unused backup path outside PLANE_HOME")
    required = set(compose(home, config, "config", "--services", capture=True).split())
    running = set(compose(home, config, "ps", "--status", "running", "--services", capture=True).split())
    if not required or running != required:
        raise ValueError("Start all services before backing up")
    # Pull the helper before the maintenance window, never while the instance is down.
    subprocess.run(["docker", "run", "--rm", "--network", "none", HELPER, "python", "-V"], check=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp)
        shutil.copyfile(home / "plane.env", stage / "plane.env")
        try:
            compose(home, config, "stop")
            stopped = compose(home, config, "ps", "--all", "--format", "json", capture=True)
            # Compose v2 has used both an array and one JSON object per line.
            rows = (
                json.loads(stopped)
                if stopped.lstrip().startswith("[")
                else [json.loads(line) for line in stopped.splitlines() if line.strip()]
            )
            if {row["Service"] for row in rows} != required or any(
                row["State"] != "exited" or int(row["ExitCode"]) not in (0, 143) for row in rows
            ):
                raise RuntimeError("Services failed to stop cleanly")
            transfer("backup", home, stage / "volumes.tar.gz")
        finally:
            compose(home, config, "start")
        (stage / "checksums.json").write_text(json.dumps(checksums(stage), indent=2))
        stage.rename(destination)


def restore(home, source):
    if home.exists() or source in home.parents:
        raise ValueError("Restore requires an unused PLANE_HOME outside the backup")
    if checksums(source) != json.loads((source / "checksums.json").read_text()):
        raise ValueError("Backup checksum mismatch")
    with tempfile.TemporaryDirectory(dir=home.parent) as temp:
        stage = Path(temp)
        (stage / "data").mkdir()
        shutil.copyfile(source / "plane.env", stage / "plane.env")
        validate(dict(line.split("=", 1) for line in (stage / "plane.env").read_text().splitlines()))
        transfer("restore", stage, source / "volumes.tar.gz")
        stage.rename(home)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    up = commands.add_parser("up")
    up.add_argument("--aio", action="store_true")
    up.add_argument("--url")
    up.add_argument("--port")
    for action in ("backup", "restore"):
        commands.add_parser(action).add_argument("directory", type=Path)
    for action in ("down", "ps", "logs"):
        commands.add_parser(action)
    args = cli.parse_args()
    home = Path(os.environ.get("PLANE_HOME", "~/.local/share/plane")).expanduser().resolve()
    if args.command == "backup" and HERE.parent in args.directory.resolve().parents:
        raise ValueError("Keep backups outside the build context")
    if HERE.parent == home or HERE.parent in home.parents:
        raise ValueError("Keep PLANE_HOME outside the source tree and Docker build context")
    home.parent.mkdir(parents=True, exist_ok=True)
    with (home.parent / f".{home.name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == "restore":
            restore(home, args.directory.resolve())
            print(f"Restored to {home}. Check plane.env, then run 'up' without flags.")
            return
        config = configure(home, args)
        if args.command == "backup":
            backup(home, config, args.directory.resolve())
            print(f"Backup complete at {args.directory}. Protect it like a password.")
        elif args.command == "up":
            compose(home, config, "up", "--build", "--detach", "--wait", "--wait-timeout", "480")
            print(f"Plane is available at {config['WEB_URL']}")
        else:
            compose(home, config, args.command)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Plane: {error}")

"""Opt-in integration test on a disposable Docker host. Requires a new scratch directory."""

import argparse
import contextlib
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from deployments import plane

PROBE = """
import os
import sys
from urllib.error import HTTPError
from urllib.request import urlopen

import boto3
import psycopg
import redis

env = os.environ
cache = redis.Redis.from_url(env.get('REDIS_URL') or 'redis://:' + env['REDIS_PASSWORD'] + '@127.0.0.1:6379/0')
s3 = boto3.client('s3', endpoint_url=env['AWS_S3_ENDPOINT_URL'])
with psycopg.connect(host=env['POSTGRES_HOST'], user='plane', dbname='plane', password=env['POSTGRES_PASSWORD']) as db:
    if sys.argv[1] == 'seed':
        db.execute('CREATE TABLE recovery_test AS SELECT 42 AS value')
        cache.set('recovery_test', b'redis')
        s3.put_object(Bucket='uploads', Key='recovery_test', Body=b'minio')
    assert db.execute('SELECT value FROM recovery_test').fetchone() == (42,)
    assert cache.get('recovery_test') == b'redis'
    assert s3.get_object(Bucket='uploads', Key='recovery_test')['Body'].read() == b'minio'
# Verify the object remains private both before backup and after restore.
try:
    with urlopen(env['AWS_S3_ENDPOINT_URL'] + '/uploads/recovery_test', timeout=10):
        raise AssertionError('Anonymous read of the recovery object succeeded')
except HTTPError as error:
    if error.code != 403:
        raise
"""


def cli(home, *args):
    subprocess.run(
        [sys.executable, plane.HERE / "plane.py", *args],
        env={**os.environ, "PLANE_HOME": str(home)},
        check=True,
    )


def check_static_apps(port):
    """Exercise history fallback and the actual Web and Space bundles via the gateway."""
    origin = f"http://127.0.0.1:{int(port)}"
    for page, prefix in (("/god-mode/email", "/assets/"), ("/spaces/project-not-published", "/spaces/assets/")):
        with urlopen(origin + page, timeout=10) as response:
            html = response.read().decode()
        script = re.search(r'<script\b[^>]*\bsrc="([^"]+\.js)"', html)
        assert script and script[1].startswith(prefix), f"Wrong application at {page}"
        with urlopen(origin + script[1], timeout=10) as response:
            assert "javascript" in response.headers.get_content_type() and response.read(1)
        try:
            with urlopen(origin + prefix + "missing-chunk.js", timeout=10):
                raise AssertionError("Missing JavaScript must not fall back to the app shell")
        except HTTPError as error:
            if error.code != 404:
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--aio", action="store_true")
    parser.add_argument("--port", default="18080")
    args = parser.parse_args()
    root = args.directory.resolve()
    root.mkdir(mode=0o700)
    args.command = "ps"
    for phase in ("seed", "verify"):
        home = root / phase
        if phase == "verify":
            cli(home, "restore", root / "backup")
        flags = ["--port", args.port] + (["--aio"] if args.aio else [])
        try:
            cli(home, "up", *(flags if phase == "seed" else []))
            check_static_apps(args.port)
            service = "aio" if args.aio else "api"
            plane.compose(
                home, plane.configure(home, args), "exec", "-T", service, "python", "-c", PROBE, phase
            )
            if phase == "seed":
                cli(home, "backup", root / "backup")
        except subprocess.CalledProcessError:
            if (home / "plane.env").is_file():
                cli(home, "ps")
                config = plane.configure(home, args)
                # Only this disposable installation is inspected. Scrub its keys.
                commands = [("logs", "--tail", "60", "--no-color", "aio" if args.aio else "api")]
                if args.aio:
                    commands.append(("exec", "-T", "aio", "sh", "-c", "tail -n 15 /tmp/plane-*.log"))
                for command in commands:
                    with contextlib.suppress(subprocess.CalledProcessError):
                        output = plane.compose(home, config, *command, capture=True)
                        for key in plane.KEY_BYTES:
                            output = output.replace(config[key], "[redacted]")
                        print(output, file=sys.stderr)
            raise
        finally:
            if (home / "plane.env").is_file():
                cli(home, "down")
    print("Verified all stores. Disposable data and credentials remain in", root)


if __name__ == "__main__":
    main()

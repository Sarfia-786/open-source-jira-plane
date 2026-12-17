"""Startup barriers for the bundled single-API deployments."""

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import psycopg
import redis


def http(url):
    with urlopen(url, timeout=2) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")


def stores():
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        user="plane",
        dbname="plane",
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=3,
    ):
        pass
    redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=2, socket_connect_timeout=2).ping()
    http(os.environ["AWS_S3_ENDPOINT_URL"] + "/minio/health/ready")


def wait_for(check):
    for _ in range(90):
        try:
            check()
            return
        except (OSError, psycopg.OperationalError, redis.RedisError, RuntimeError) as error:
            print(f"Waiting for {check.__name__} ({type(error).__name__})", flush=True)
            time.sleep(2)
    raise SystemExit(f"Timed out waiting for {check.__name__}")


def api():
    http("http://127.0.0.1:8000/api/instances/")


def main(task):
    if task == "check":
        os.environ.setdefault(
            "REDIS_URL", "redis://:" + os.environ["REDIS_PASSWORD"] + "@127.0.0.1:6379/0"
        )
        # AIO readiness covers the proxy and each of its application upstreams.
        for service in ("worker", "beat"):
            os.kill(int(Path(f"/tmp/{service}.pid").read_text()), 0)
        stores()
        for path in ("/api/instances/", "/", "/spaces/"):
            http("http://127.0.0.1:8080" + path)
    elif task == "check-api":
        stores()
        api()
    elif task == "api":
        wait_for(stores)
        subprocess.run([sys.executable, "manage.py", "migrate", "--noinput"], check=True)
        os.execl("./bin/takeoff", "./bin/takeoff")
    elif task in ("worker", "beat"):
        # In AIO all processes start together. In Compose depends_on gates the workers.
        args = ["--concurrency=2"] if task == "worker" else ["--schedule=/tmp/plane-beat"]
        if os.environ["POSTGRES_HOST"] == "127.0.0.1":
            wait_for(api)
            args.append(f"--pidfile=/tmp/{task}.pid")
        os.execvp("celery", ["celery", "-A", "plane", task, "-l", "info", *args])
    else:
        raise SystemExit("Unknown service")


if __name__ == "__main__":
    main(sys.argv[1])

"""Offline physical backup of the three bundled stores, also used by Helm."""

import argparse
import gzip
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

STORES = ("pgdata", "redisdata", "uploads")


def validate(root):
    if (root / "pgdata/postmaster.pid").exists():
        raise ValueError("PostgreSQL is running or did not shut down cleanly")
    if (root / "pgdata/PG_VERSION").read_text().strip() != "15":
        raise ValueError("Expected a PostgreSQL 15 snapshot")
    for name in ("pgdata/global/pg_control", "redisdata/appendonlydir/appendonly.aof.manifest"):
        if not (root / name).is_file() or not (root / name).stat().st_size:
            raise ValueError(f"Missing or empty {name}")
    aof = root / "redisdata/appendonlydir"
    for entry in (aof / "appendonly.aof.manifest").read_text().splitlines():
        fields = entry.split()
        if len(fields) < 2 or fields[0] != "file" or "/" in fields[1] or not (aof / fields[1]).is_file():
            raise ValueError("Invalid Redis manifest or missing AOF segment")
    for name in ("uploads/.minio.sys", "uploads/uploads"):
        if not (root / name).is_dir():
            raise ValueError(f"Missing MinIO directory {name}")


def safe_member(member):
    path = PurePosixPath(member.name)
    if not path.parts or path.parts[0] not in STORES or ".." in path.parts:
        raise ValueError(f"Invalid snapshot path {member.name!r}")
    if not (member.isfile() or member.isdir()):
        raise ValueError(f"Links and special files are not supported: {member.name!r}")
    return member


def backup(root, output):
    validate(root)
    with tarfile.open(fileobj=output, mode="w|gz") as archive:
        for store in STORES:
            archive.add(root / store, arcname=store, filter=safe_member)


def restore(root, source):
    if any(item.name != "lost+found" for item in root.iterdir()):
        raise ValueError("Restore requires an empty data directory")
    # Stage on the destination filesystem. Never follow links or replace existing files.
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp)
        with (
            gzip.GzipFile(fileobj=source, mode="rb") as stream,
            tarfile.open(fileobj=stream, mode="r|") as archive,
        ):
            for member in archive:
                safe_member(member)
                target = stage / member.name
                if member.isdir():
                    target.mkdir(mode=0o700)
                else:
                    with archive.extractfile(member) as src, target.open("xb") as dest:
                        shutil.copyfileobj(src, dest)
                    os.chmod(target, 0o600)
                # Split containers have different UIDs. AIO on Kubernetes has a single UID.
                if os.getuid() == 0:
                    os.chown(target, member.uid, member.gid)
                os.utime(target, (member.mtime, member.mtime))
            # tar stops at the end marker. Drain gzip to verify the CRC and trailer as well.
            while stream.read(1024 * 1024):
                pass
        validate(stage)
        for store in STORES:
            (stage / store).rename(root / store)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "restore"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.operation == "backup":
        backup(args.directory, sys.stdout.buffer)
    else:
        restore(args.directory, sys.stdin.buffer)

"""Run from the repository root with python3 -m unittest discover -s deployments/tests."""

import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from deployments import plane, snapshot


def local_transfer(operation, home, archive):
    # Use the actual streaming archive code without needing a Docker daemon.
    with archive.open("xb" if operation == "backup" else "rb") as stream:
        getattr(snapshot, operation)(home / "data", stream)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        previous = os.umask(0o077)
        self.addCleanup(os.umask, previous)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "source"
        self.destination = self.root / "snapshot"
        self.target = self.root / "recovered"
        self.args = SimpleNamespace(command="up", aio=False, url=None, port=None)
        self.config = plane.configure(self.home, self.args)
        self.files = {
            "pgdata/PG_VERSION": b"15\n",
            "pgdata/global/pg_control": b"db",
            "redisdata/appendonlydir/appendonly.aof.manifest": b"file appendonly.aof.1.incr.aof seq 1 type i\n",
            "redisdata/appendonlydir/appendonly.aof.1.incr.aof": b"queue",
            "uploads/.minio.sys/format.json": b"metadata",
            "uploads/uploads/project/file with spaces/xl.meta": b"\xff\x00\x92",
        }
        for path, data in self.files.items():
            file = self.home / "data" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)

    def test_config_persists_unique_credentials_and_mode(self):
        self.assertEqual(self.config, plane.configure(self.home, self.args))
        self.args.aio = True
        with self.assertRaises(ValueError):
            plane.configure(self.home, self.args)
        aio = plane.configure(self.target, self.args)
        self.assertEqual(aio["PLANE_MODE"], "aio")
        self.assertEqual((self.target / "plane.env").stat().st_mode & 0o777, 0o600)
        for key in plane.KEY_BYTES:
            self.assertNotEqual(self.config[key], aio[key])

    def test_invalid_configuration(self):
        for key, value in [
            ("PLANE_PORT", "65536"),
            ("WEB_URL", "https://user@host"),
            ("WEB_URL", "https://host/path"),
            ("ARCH", "other"),
            ("REDIS_PASSWORD", "test$unsafe"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                plane.validate({**self.config, key: value})

    def take_backup(self, *, fail=False, code=0):
        events = []

        def compose(home, config, *args, capture=False):
            events.append(args[0])
            if args[:2] == ("ps", "--all"):
                return json.dumps({"Service": "api", "State": "exited", "ExitCode": code})
            return "api\n"

        def transfer(*args):
            events.append("archive")
            if fail:
                raise OSError("out of space")
            local_transfer(*args)

        self.events = events
        with (
            patch.object(plane, "compose", compose),
            patch.object(plane, "transfer", transfer),
            patch.object(subprocess, "run"),
        ):
            plane.backup(self.home, self.config, self.destination)

    def test_round_trip_all_stores_and_secrets(self):
        self.take_backup()
        self.assertEqual(self.events, ["config", "ps", "stop", "ps", "archive", "start"])
        with patch.object(plane, "transfer", local_transfer):
            plane.restore(self.target, self.destination)
        self.assertEqual(plane.configure(self.target, self.args), self.config)
        for path, data in self.files.items():
            self.assertEqual((self.target / "data" / path).read_bytes(), data)

    def test_failed_backup_restarts_stack_without_publishing(self):
        with self.assertRaises(OSError):
            self.take_backup(fail=True)
        self.assertEqual(self.events[-1], "start")
        self.assertFalse(self.destination.exists())

    def test_forced_shutdown_aborts_and_restarts(self):
        with self.assertRaises(RuntimeError):
            self.take_backup(code=137)
        self.assertNotIn("archive", self.events)
        self.assertEqual(self.events[-1], "start")

    def test_corruption_rejected_before_restore(self):
        self.take_backup()
        for name in plane.FILES:
            file = self.destination / name
            original = file.read_bytes()
            file.write_bytes(original + b"corruption")
            with self.assertRaisesRegex(ValueError, "checksum"):
                plane.restore(self.target, self.destination)
            file.write_bytes(original)
            self.assertFalse(self.target.exists())

    def test_refuse_to_overwrite(self):
        self.take_backup()
        with self.assertRaises(ValueError):
            plane.restore(self.home, self.destination)
        with self.assertRaises(ValueError):
            self.take_backup()
        with self.assertRaises(ValueError):
            snapshot.restore(self.home / "data", io.BytesIO())

    def test_invalid_or_running_store_rejected(self):
        for path, contents in [
            ("pgdata/postmaster.pid", "1"),
            ("pgdata/PG_VERSION", "16"),
            ("redisdata/appendonlydir/appendonly.aof.manifest", ""),
        ]:
            file = self.home / "data" / path
            file.write_text(contents)
            with self.assertRaises(ValueError):
                snapshot.backup(self.home / "data", io.BytesIO())
            if path in self.files:
                file.write_bytes(self.files[path])
            else:
                file.unlink()

    def test_truncated_stream_never_installs_partial_data(self):
        data = io.BytesIO()
        snapshot.backup(self.home / "data", data)
        self.target.mkdir()
        with self.assertRaises(EOFError):
            snapshot.restore(self.target, io.BytesIO(data.getvalue()[:-6]))
        self.assertEqual(list(self.target.iterdir()), [])

    def test_missing_redis_segment(self):
        (self.home / "data/redisdata/appendonlydir/appendonly.aof.1.incr.aof").unlink()
        with self.assertRaisesRegex(ValueError, "AOF segment"):
            snapshot.backup(self.home / "data", io.BytesIO())

    def test_archive_paths_links_and_incomplete_sets(self):
        self.target.mkdir()
        for name, kind in [
            ("pgdata/../../outside", tarfile.REGTYPE),
            ("/etc", tarfile.DIRTYPE),
            ("pgdata/link", tarfile.SYMTYPE),
            ("pgdata/link", tarfile.LNKTYPE),
            ("pgdata", tarfile.DIRTYPE),
        ]:
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w:gz") as tar:
                member = tarfile.TarInfo(name)
                member.type = kind
                tar.addfile(member)
            data.seek(0)
            with self.subTest(name=name), self.assertRaises((ValueError, FileNotFoundError)):
                snapshot.restore(self.target, data)
            self.assertEqual(list(self.target.iterdir()), [])

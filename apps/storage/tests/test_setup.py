"""Verify private storage setup with Compose's parser, without starting containers."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


class StorageSetupTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        for name in (
            "setup.sh",
            ".env.example",
            "apps/web/.env.example",
            "apiserver/.env.example",
            "deploy/selfhost/variables.env",
            "deploy/selfhost/docker-compose.yml",
            "deploy/coolify/coolify-docker-compose.yml",
            "docker-compose-local.yml",
            "docker-compose.yml",
        ):
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, target)

    def setup(self, *args):
        subprocess.run(["bash", "setup.sh", *args], cwd=self.root, check=True)

    def services(self, manifest, env_file=".env"):
        cmd = (
            ["docker-compose"]
            if shutil.which("docker-compose")
            else ["docker", "compose"]
        )
        output = subprocess.check_output(
            [
                *cmd,
                "--env-file",
                env_file,
                "-f",
                manifest,
                "config",
                "--format",
                "json",
            ],
            cwd=self.root,
            env={"PATH": os.environ["PATH"], "HOME": str(self.root)},
        )
        return json.loads(output)["services"]

    def assert_private_setup(self, services):
        storage = services["plane-minio"]["environment"]
        user, secret = storage["MINIO_ROOT_USER"], storage["MINIO_ROOT_PASSWORD"]
        self.assertRegex(user, r"^[0-9a-f]{20}$")
        self.assertRegex(secret, r"^[0-9a-f]{40}$")
        for name in ("api", "worker", "beat-worker", "migrator"):
            env = services[name]["environment"]
            self.assertEqual(env["AWS_ACCESS_KEY_ID"], user)
            self.assertEqual(env["AWS_SECRET_ACCESS_KEY"], secret)
            self.assertEqual(
                env["AWS_S3_ENDPOINT_URL"],
                services["proxy"]["environment"]["STORAGE_UPSTREAM"],
            )
            self.assertEqual(
                env["AWS_S3_BUCKET_NAME"],
                services["proxy"]["environment"]["BUCKET_NAME"],
            )
        return secret

    def test_local_setup_preserves_settings_and_matches_both_stacks(self):
        self.setup()
        for manifest in ("docker-compose-local.yml", "docker-compose.yml"):
            self.assert_private_setup(self.services(manifest))
        files = [self.root / name for name in (".env", "apiserver/.env", "apps/web/.env")]
        before = [f.read_bytes() for f in files]
        self.setup()
        self.assertEqual(before, [f.read_bytes() for f in files])
        files[0].unlink()
        self.setup()
        self.assert_private_setup(self.services("docker-compose-local.yml"))

    def test_selfhost_keys_unique_per_install_and_preserved_on_upgrade(self):
        manifest = "deploy/selfhost/docker-compose.yml"
        self.setup("--selfhost")
        original = (self.root / ".env").read_bytes()
        self.assertEqual((self.root / ".env").stat().st_mode & 0o777, 0o600)
        first = self.assert_private_setup(self.services(manifest))
        self.setup("--selfhost")
        self.assertEqual(original, (self.root / ".env").read_bytes())
        self.setup("--selfhost", "second.env")
        other = self.assert_private_setup(self.services(manifest, "second.env"))
        self.assertNotEqual(first, other)

    def test_coolify_can_use_minio_credentials_or_explicit_aws_keys(self):
        manifest = "deploy/coolify/coolify-docker-compose.yml"
        config = self.root / ".env"
        config.write_text(
            "MINIO_ROOT_USER="
            + "a" * 20
            + "\nMINIO_ROOT_PASSWORD="
            + "b" * 40
            + "\nSECRET_KEY=disposable-test\n"
        )
        self.assert_private_setup(self.services(manifest))
        with config.open("a") as stream:
            stream.write(
                "USE_MINIO=0\nAWS_S3_ENDPOINT_URL=\nAWS_ACCESS_KEY_ID=external\nAWS_SECRET_ACCESS_KEY=example\n"
            )
        services = self.services(manifest)
        env = services["api"]["environment"]
        self.assertEqual(env["AWS_S3_ENDPOINT_URL"], "")
        self.assertEqual(env["AWS_ACCESS_KEY_ID"], "external")
        self.assertEqual(env["AWS_SECRET_ACCESS_KEY"], "example")
        self.assertNotEqual(
            services["plane-minio"]["environment"]["MINIO_ROOT_PASSWORD"], "example"
        )


if __name__ == "__main__":
    unittest.main()

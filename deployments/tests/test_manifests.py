"""Exercise the real Compose and Helm parsers when installed."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from deployments import plane


class ManifestTests(unittest.TestCase):
    def test_compose(self):
        if shutil.which("docker-compose"):
            cmd = ["docker-compose"]
        elif shutil.which("docker"):
            cmd = ["docker", "compose"]
        else:
            self.skipTest("Docker Compose v2 required")
        with tempfile.TemporaryDirectory() as tmp:
            for aio in (False, True):
                home = Path(tmp) / str(aio)
                config = plane.configure(
                    home, SimpleNamespace(command="up", aio=aio, url=None, port=None)
                )
                manifest = plane.HERE / config["PLANE_MODE"] / "compose.yaml"
                result = subprocess.check_output(
                    [*cmd, "--env-file", "/dev/null", "-f", manifest, "config", "--format", "json"],
                    env={
                        **os.environ,
                        **config,
                        "PLANE_DATA": str(home / "data"),
                        "PLANE_SCHEME": "http",
                    },
                )
                services = json.loads(result)["services"]
                expected = (
                    {"aio"}
                    if aio
                    else {"web", "space", "api", "worker", "beat", "db", "redis", "minio", "proxy"}
                )
                self.assertEqual(set(services), expected)
                self.assertEqual(
                    {k for k, v in services.items() if "ports" in v}, {"aio" if aio else "proxy"}
                )
                for service in services.values():
                    if "build" in service:
                        build = service["build"]
                        context = Path(build["context"])
                        self.assertEqual(context, plane.HERE.parent)
                        self.assertIn(
                            " AS " + build["target"] + "\n", (context / "Dockerfile").read_text()
                        )
                if not aio:
                    self.assertEqual(services["proxy"]["build"]["target"], "proxy")
                    self.assertEqual(
                        services["proxy"]["environment"]["STORAGE_UPSTREAM"],
                        services["api"]["environment"]["AWS_S3_ENDPOINT_URL"],
                    )
                    self.assertEqual(
                        services["api"]["environment"]["AWS_SECRET_ACCESS_KEY"],
                        services["minio"]["environment"]["MINIO_ROOT_PASSWORD"],
                    )
                    self.assertEqual(
                        services["db"]["environment"]["POSTGRES_PASSWORD"],
                        services["worker"]["environment"]["POSTGRES_PASSWORD"],
                    )

    @unittest.skipUnless(shutil.which("helm"), "Helm required")
    def test_chart(self):
        chart = plane.HERE / "helm"
        cmd = ["helm", "template", "demo", chart]
        normal = subprocess.check_output(cmd, text=True)
        self.assertIn("volumeClaimTemplates:", normal)
        self.assertEqual(normal.count("secretKeyRef:"), 5)
        maintenance = subprocess.check_output(
            cmd + ["--set", "maintenance=true,storage.existingClaim=pvc"], text=True
        )
        self.assertIn('claimName: "pvc"', maintenance)
        self.assertNotIn("secretKeyRef:", maintenance)
        self.assertNotIn("startupProbe:", maintenance)
        ingress = cmd + ["--set", "ingress.enabled=true,webUrl=https://plane.example.org"]
        self.assertNotEqual(subprocess.run(ingress, check=False, capture_output=True).returncode, 0)
        tls = subprocess.check_output(ingress + ["--set", "ingress.tlsSecret=cert"], text=True)
        self.assertIn('host: "plane.example.org"', tls)
        self.assertIn('secretName: "cert"', tls)

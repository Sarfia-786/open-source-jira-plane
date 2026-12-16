"""Exercise the production binary, including TLS termination and WebSocket upgrades."""

import asyncio
import os
import socket
import ssl
import subprocess
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from yarl import URL


def backend(name):
    async def echo(request):
        if request.headers.get("Upgrade", "").lower() == "websocket":
            ws = web.WebSocketResponse()
            await ws.prepare(request)
            async for message in ws:
                await ws.send_str(f"{name}:{message.data}")
            return ws
        return web.json_response(
            {
                "service": name,
                "path": request.raw_path,
                "method": request.method,
                "body": await request.text(),
                "host": request.host,
                "forwarded_host": request.headers.get("X-Forwarded-Host"),
                "scheme": request.headers.get("X-Forwarded-Proto"),
                "client": request.headers.get("X-Forwarded-For"),
                "cookie": request.headers.get("Cookie"),
                "csrf": request.headers.get("X-CSRFToken"),
            }
        )

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", echo)
    return TestServer(app)


class ProxyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.env = {}
        for name in ("web", "api", "space", "admin", "live", "storage"):
            server = backend(name)
            await server.start_server()
            self.addAsyncCleanup(server.close)
            self.env[f"{name.upper()}_UPSTREAM"] = str(server.make_url("/"))
        self.http = ClientSession()
        self.addAsyncCleanup(self.http.close)

    @asynccontextmanager
    async def proxy(self, tls=False, **settings):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"{'https' if tls else 'http'}://127.0.0.1:{port}"
        with tempfile.TemporaryDirectory() as tmp:
            context = True
            if tls:
                cert, key = Path(tmp, "cert.pem"), Path(tmp, "key.pem")
                subprocess.run(
                    [
                        "openssl",
                        "req",
                        "-x509",
                        "-newkey",
                        "rsa:2048",
                        "-nodes",
                        "-keyout",
                        key,
                        "-out",
                        cert,
                        "-days",
                        "1",
                        "-subj",
                        "/CN=localhost",
                        "-addext",
                        "subjectAltName=IP:127.0.0.1",
                    ],
                    check=True,
                    capture_output=True,
                )
                settings.update(PROXY_TLS_CERT=str(cert), PROXY_TLS_KEY=str(key))
                context = ssl.create_default_context(cafile=str(cert))
            process = await asyncio.create_subprocess_exec(
                os.environ["PLANE_PROXY_BINARY"],
                env={**self.env, "PROXY_PORT": str(port), **settings},
            )
            try:
                for _ in range(100):
                    if process.returncode is not None:
                        self.fail("proxy exited during startup")
                    try:
                        async with self.http.get(url + "/healthz", ssl=context) as res:
                            self.assertEqual(res.status, 200)
                        break
                    except OSError:
                        await asyncio.sleep(0.02)
                else:
                    self.fail("proxy did not become healthy")
                yield url, context
            finally:
                if process.returncode is None:
                    process.terminate()
                await process.wait()

    async def test_routes_and_forwarding(self):
        async with self.proxy(BUCKET_NAME="files") as (url, _):
            for name, prefix in [
                ("api", "/api"),
                ("admin", "/god-mode"),
                ("space", "/spaces"),
                ("live", "/live"),
                ("storage", "/files"),
                ("web", "/project"),
            ]:
                for path in (prefix, prefix + "/folder%2Fitem?q=a%2Fb&q=c"):
                    with self.subTest(path=path):
                        headers = {
                            "Host": "plane.example",
                            "X-Forwarded-For": "192.0.2.99",
                            "X-Forwarded-Proto": "https",
                        }
                        # Keep the escaped path and query as supplied on the wire.
                        async with self.http.post(
                            URL(url + path, encoded=True), headers=headers, data="test"
                        ) as res:
                            self.assertEqual(res.status, 200)
                            data = await res.json()
                            self.assertEqual(
                                (
                                    data["service"],
                                    data["path"],
                                    data["body"],
                                    data["method"],
                                ),
                                (name, path, "test", "POST"),
                            )
                            self.assertEqual(data["forwarded_host"], "plane.example")
                            if name == "storage":
                                # MinIO verifies the host used to sign the request.
                                expected = URL(self.env["STORAGE_UPSTREAM"]).raw_authority
                                self.assertEqual(data["host"], expected)
                            else:
                                self.assertEqual(data["host"], "plane.example")
                            self.assertEqual(data["scheme"], "http")
                            self.assertEqual(data["client"], "127.0.0.1")
            for path in (
                "/",
                "/apiary",
                "/spaceship",
                "/god-mode-extra",
                "/lively",
                "/uploads/f",
            ):
                async with self.http.get(url + path) as res:
                    self.assertEqual((await res.json())["service"], "web")

    async def test_signed_download_does_not_forward_session_to_storage(self):
        headers = {"Cookie": "sessionid=test-session", "X-CSRFToken": "test-token"}
        async with self.proxy(BUCKET_NAME="files") as (url, _):
            async with self.http.get(url + "/api/assets/avatar.png", headers=headers) as res:
                data = await res.json()
                self.assertEqual(data["cookie"], headers["Cookie"])
                self.assertEqual(data["csrf"], headers["X-CSRFToken"])
            path = "/files/avatar.png?X-Amz-Signature=abc&key=a%2Fb"
            async with self.http.get(URL(url + path, encoded=True), headers=headers) as res:
                data = await res.json()
                self.assertEqual(data["path"], path)
                self.assertIsNone(data["cookie"])
                self.assertIsNone(data["csrf"])

    async def test_admin_fallback_and_offline_live(self):
        async with self.proxy(
            ADMIN_UPSTREAM="",
            LIVE_UPSTREAM="http://127.0.0.1:1",
            PROXY_EXTERNAL_SCHEME="https",
        ) as (url, _):
            async with self.http.get(url + "/live") as res:
                self.assertEqual(res.status, 502)
            async with self.http.get(url + "/god-mode/") as res:
                data = await res.json()
                self.assertEqual((data["service"], data["scheme"]), ("web", "https"))
            async with self.http.get(url + "/healthz") as res:
                self.assertEqual(res.status, 200)

    async def test_upload_limits(self):
        async def chunks():
            yield b"ab"
            yield b"cd"

        async with self.proxy(FILE_SIZE_LIMIT="3") as (url, _):
            for body, status in [(b"abc", 200), (b"abcd", 413), (chunks(), 413)]:
                async with self.http.post(url + "/api/upload", data=body) as res:
                    self.assertEqual(res.status, status)

    async def test_invalid_configuration_fails_startup(self):
        for settings in (
            {"ADMIN_UPSTREAM": "localhost:8080/admin"},
            {"BUCKET_NAME": "live"},
            {"FILE_SIZE_LIMIT": "-1"},
            {"PROXY_TLS_CERT": "/tmp/incomplete-pair"},
        ):
            with self.subTest(settings=settings):
                proc = await asyncio.create_subprocess_exec(
                    os.environ["PLANE_PROXY_BINARY"],
                    env={**self.env, "PROXY_PORT": "0", **settings},
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    _, stderr = await asyncio.wait_for(proc.communicate(), 3)
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(next(iter(settings)).encode(), stderr)
                finally:
                    if proc.returncode is None:
                        proc.kill()
                        await proc.wait()

    async def test_websockets_and_tls(self):
        for tls in (False, True):
            async with self.proxy(tls=tls) as (url, context):
                async with self.http.get(url + "/api/", ssl=context) as res:
                    self.assertEqual(
                        (await res.json())["scheme"], "https" if tls else "http"
                    )
                    self.assertEqual("Strict-Transport-Security" in res.headers, tls)
                async with self.http.ws_connect(url + "/live/room", ssl=context) as ws:
                    await ws.send_str("hello")
                    self.assertEqual(await ws.receive_str(timeout=2), "live:hello")


if __name__ == "__main__":
    unittest.main()

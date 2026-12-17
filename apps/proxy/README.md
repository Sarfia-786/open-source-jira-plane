# Plane reverse proxy

The proxy publishes one port for the site. The root Compose stack publishes port 80 by default. Change `NGINX_PORT` to use another host port. Requests keep their path, query string, and method. WebSocket upgrades work on the same routes as HTTP.

| Path | Upstream setting | Compose default |
| --- | --- | --- |
| `/api` and descendants | `API_UPSTREAM` | `http://api:8000` |
| `/god-mode` and descendants | `ADMIN_UPSTREAM` | Same as Web, which serves the existing admin pages |
| `/spaces` and descendants | `SPACE_UPSTREAM` | `http://space:3000` (port 4000 in local development) |
| `/live` and descendants | `LIVE_UPSTREAM` | `http://live:3000` |
| `/<bucket>` and descendants | `STORAGE_UPSTREAM` | `http://plane-minio:9000` |
| `/healthz` | Local liveness check | HTTP 200 |
| All other paths | `WEB_UPSTREAM` | `http://web:3000` |

Set each upstream to its HTTP or HTTPS origin. Services mounted at a prefix should serve that prefix. Space builds use the `/spaces` base path. The baseline includes the admin UI in Web. Set `ADMIN_UPSTREAM` for a separate admin service and `LIVE_UPSTREAM` for a collaboration server. Until a live server is available, a live request returns 502 and other routes continue serving.

The bucket route follows the Compose bucket setting (`AWS_S3_BUCKET_NAME`, default `uploads`). The proxy process reads `BUCKET_NAME`. `FILE_SIZE_LIMIT` defaults to 5242880 bytes. The proxy forwards the public host to app services and uses the storage origin's host for bucket requests.

## HTTPS on the same port

From the repository root, put the full certificate chain in `fullchain.pem` and its private key in `privkey.pem` in one directory. Grant the container user (UID 65532) read access to those files. Run:

```sh
PROXY_CERT_DIR=/absolute/path/to/certs NGINX_PORT=443 \
  docker compose -f docker-compose.yml -f apps/proxy/compose.tls.yml up -d --build
```

The TLS overlay enables HTTPS and WSS on the published port. Restart the proxy after certificate renewal. Set `WEB_URL` and `CORS_ALLOWED_ORIGINS` to the public HTTPS origin.

For a deployment where Coolify or another ingress terminates TLS, keep the proxy on HTTP internally and set `PROXY_EXTERNAL_SCHEME=https` when that ingress serves HTTPS exclusively. The proxy derives forwarding headers from the incoming connection and configured scheme. It discards client-supplied forwarding chains.

## Local verification

Run from this directory with Go 1.27.5 or newer, Python 3, and OpenSSL:

```sh
CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /tmp/plane-proxy .
python -m venv /tmp/plane-proxy-tests
/tmp/plane-proxy-tests/bin/pip install -r tests/requirements.txt
PLANE_PROXY_BINARY=/tmp/plane-proxy /tmp/plane-proxy-tests/bin/python tests/test_proxy.py
```

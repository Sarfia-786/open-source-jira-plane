# Install and recover a single Plane instance

These commands target new installations from this checkout. Existing `deploy/selfhost` stacks use different volume names and credentials. Keep using their original configuration until you have a tested migration. The new installer will never adopt or erase those volumes.

**Before public use** complete the Epic 0 security work in [tracker #1](https://github.com/Sarfia-786/open-source-jira-plane/issues/1). MinIO stores private uploads. Keep the storage endpoint internal and protect signed download URLs until they expire. Both Docker modes bind the gateway to loopback. The PostgreSQL, MinIO and Redis ports stay internal.

## One-command installation on a Linux VPS

The split and all-in-one images both run the repository’s Go reverse proxy. Only its HTTP port is published. The all-in-one image serves both Vite builds on a single loopback Nginx server behind the gateway. Both images build MinIO from the same pinned upstream Git commit.

Use a local Docker Engine with BuildKit and Compose v2.24 or newer, Git and Python 3.10+. Run these commands in the repository root as the same Docker-enabled user each time. Allow room for the Go and Node builds, all volumes and at least one extra copy of the data. The first build requires access to image registries, GitHub, Go modules, pnpm, Debian and PyPI.

For separate Web, Space, API, worker, scheduler, gateway and storage containers, run

```sh
python3 deployments/plane.py up
```

For a single container on a new host, run

```sh
python3 deployments/plane.py up --aio
```

Each command builds from local source, creates credentials, initializes the stores, migrates Django and waits for readiness. Space uses `/spaces` and instance administration uses `/god-mode`. To access a remote server privately, run `ssh -L 8080:127.0.0.1:8080 user@your-vps` on your workstation, then open `http://localhost:8080` and finish first-admin setup. Verify the public endpoints with

```sh
curl -fsS http://127.0.0.1:8080/api/instances/
curl -fsS http://127.0.0.1:8080/spaces/ >/dev/null
```

For a domain, add `--url https://plane.example.org --port 8080` to the **first** install. Terminate TLS on the host, preserve the original Host header, and forward all paths to `http://127.0.0.1:8080`. Redirect plain HTTP to HTTPS at that edge. The gateway derives the forwarded scheme from the configured origin. Use a dedicated hostname without a path prefix.

The default `PLANE_HOME` is `~/.local/share/plane`. Set it to an unused absolute path outside the checkout to choose a different filesystem. Keep the same setting in your service account and scheduler. The private `plane.env` contains the persisted mode, origin, port and generated secrets. The `data` directory holds the three bind-mounted stores. The AIO container initially adjusts ownership of the mount and drops to UID 10001 before starting services. All AIO processes share that UID and one failure domain. Supervisor writes lifecycle events to the container output. Process logs rotate under `/tmp/plane-*.log` inside the AIO container and are excluded from backups. Use separate containers for better isolation.

- Run `python3 deployments/plane.py ps` or `python3 deployments/plane.py logs` for diagnosis.
- Run `python3 deployments/plane.py down` to remove the containers while keeping the data.
- Run `python3 deployments/plane.py up` without flags to retry, restart or rebuild. Back up first before changing revisions. To change origin or port, stop the instance, edit only `WEB_URL` and `PLANE_PORT` in `plane.env`, then run `up`.
- Keep a record of the Git commit and image versions with each backup. Keep the installation mode and credentials unchanged. Losing `SECRET_KEY` prevents decryption of saved settings.

## Back up and restore either Docker mode

Schedule a maintenance window. Finish long-running jobs and stop incoming writes. The backup command needs a running stack. It prepares the isolated helper before shutdown, stops the project, validates the exit states, streams an offline archive and starts the original containers again even on a copy failure. An interrupted host may need `up`. The backup directory appears only after a successful copy and restart command.

```sh
mkdir -p "$HOME/plane-backups"
snapshot="$HOME/plane-backups/$(date -u +%Y%m%dT%H%M%SZ)"
python3 deployments/plane.py backup "$snapshot"
python3 deployments/plane.py ps
```

For unattended backups, put those commands in a script with `set -eu`, an explicit `cd` to the checkout and any custom `PLANE_HOME`. Run it from a systemd timer or cron as the installation user. Check its exit status and copy successful backups off-host. Do not put the destination inside the checkout or the instance directory.

Each snapshot contains `plane.env`, `volumes.tar.gz` and `checksums.json`. The archive includes the PostgreSQL 15 cluster, Redis append-only files and MinIO objects and metadata. The files include secrets and user data in plaintext. Use encrypted storage and authenticated transfers. SHA-256 detects corruption. Only restore from trusted sources. External TLS keys, DNS and the host reverse proxy must be provisioned separately.

On a fresh host, check out the same revision and use the same architecture, Docker UID mapping and compatible store versions. Copy the full snapshot directory and set the shell variable `snapshot` to its absolute path. Restore **before** the first `up`. The target must not exist.

```sh
export PLANE_HOME="$HOME/plane-recovered"
python3 deployments/plane.py restore "$snapshot"
python3 deployments/plane.py up
python3 deployments/plane.py ps
```

On the same VPS, run `down` on the original instance before switching `PLANE_HOME`. Keep the original directory until verification finishes. If the domain changed, update `WEB_URL` in the recovered `plane.env` before startup. Verify a workspace, an attachment and a background task before sending traffic. For rollback, stop the recovered stack and run `up` with the original home and revision. Never run two copies against the same volumes or external integrations.

## Kubernetes with Helm 3

The chart runs one AIO StatefulSet with a ClusterIP service. It needs Kubernetes 1.25+, a storage class supporting filesystem ownership via `fsGroup`, an image registry reachable by the cluster and an existing Secret. Use a new namespace or release for each instance. A local cluster can preload the default `plane-aio:local` image. For a registry, build for the cluster architecture and use a unique tag.

```sh
set -eu
image=registry.example.org/team/plane-aio
tag=$(git rev-parse --short=12 HEAD)
docker build --target aio -t "$image:$tag" .
docker push "$image:$tag"
kubectl create namespace plane
python3 - <<'PY' | kubectl -n plane create secret generic plane-credentials --from-env-file=/dev/stdin
from deployments.plane import KEY_BYTES
import secrets
for key, size in KEY_BYTES.items():
    print(f"{key}={secrets.token_hex(size)}")
PY
helm upgrade --install plane deployments/helm -n plane \
  --set-string image.repository="$image",image.tag="$tag" \
  --wait --timeout 15m
kubectl -n plane port-forward svc/plane 8080:80
```

For a private registry set `imagePullSecrets[0].name`. Override `storage.size` and `storage.storageClass` at installation, or use `storage.existingClaim` for a dedicated pre-provisioned PVC. For HTTPS, provision an ingress controller and TLS Secret, then set `webUrl=https://plane.example.org,ingress.enabled=true,ingress.className=nginx,ingress.tlsSecret=plane-tls`. Configure the ingress upload limit for the 5 MiB application limit plus multipart overhead.

### Kubernetes recovery

Retain the release values, image and Secret in encrypted storage. A StatefulSet-created PVC is retained on normal uninstall. Do not scale beyond one replica. Maintenance mode replaces the app with an idle container on the same PVC and removes it from the HTTP service.

On the source, use the installed chart revision. Restore normal service on exit even if the archive command fails.

```sh
(
  set -eu
  umask 077
  file="plane-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
  resume() {
    helm upgrade plane deployments/helm -n plane --reuse-values --set maintenance=false --wait --timeout 15m
  }
  trap resume EXIT
  helm upgrade plane deployments/helm -n plane --reuse-values --set maintenance=true --wait --timeout 15m
  kubectl -n plane exec plane-0 -- python /opt/plane/snapshot.py backup /data > "$file.partial"
  mv "$file.partial" "$file"
  sha256sum "$file" > "$file.sha256"
)
```

Restore on a fresh cluster or namespace, using an empty PVC, the original Secret, image and Helm values. Here `values.yaml` is the saved installation configuration and `file` names the transferred archive. If the restore fails, leave the pod in maintenance mode for diagnosis.

```sh
set -eu
sha256sum -c "$file.sha256"
helm install plane deployments/helm -n plane -f values.yaml --set maintenance=true --wait --timeout 15m
kubectl -n plane exec -i plane-0 -- python /opt/plane/snapshot.py restore /data < "$file"
helm upgrade plane deployments/helm -n plane --reuse-values --set maintenance=false --wait --timeout 15m
```

## Verification

```sh
python3 -m unittest discover -s deployments/tests -v
helm lint deployments/helm --strict
helm package deployments/helm -d /tmp
```

The manifest tests require Compose v2 and Helm. For full Docker drills use an isolated host with port 18080 free. Each drill builds, seeds the stores, backs up, restores into a new location, verifies all three values and shuts down the containers. The named directories must be unused and will retain their data and secrets for inspection.

```sh
python3 -m deployments.tests.docker_roundtrip "$HOME/plane-test-split"
python3 -m deployments.tests.docker_roundtrip "$HOME/plane-test-aio" --aio
```

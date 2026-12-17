# Self-host Open Source Jira Plane

Install Git, Docker Engine or Docker Desktop, and Docker Compose v2. The installer and Compose commands build the application images from this repository.

## Install from a checkout

```sh
git clone --branch main https://github.com/Sarfia-786/open-source-jira-plane.git
cd open-source-jira-plane
bash setup.sh --selfhost
```

Review `.env` before starting. Set `WEB_URL` to the site URL, `CORS_ALLOWED_ORIGINS` to the corresponding origin, and `NGINX_PORT` to the port to publish. Replace the example database password. Setup uses OpenSSL to generate a Django signing key and matching API and MinIO credentials on first installation. Existing environment files are preserved. Back up the keys before upgrading. See [environment settings](../../ENV_SETUP.md).

```sh
docker compose -f deploy/selfhost/docker-compose.yml --env-file .env up --build -d
```

Use the same Compose arguments with `ps`, `logs`, `restart`, or `down`. To upgrade, back up your database and uploads, update the checkout from `main`, compare `.env` with `deploy/selfhost/variables.env`, and run the same build and startup command. The migration service applies committed database migrations.

## Install with the setup menu

Run the setup script from the directory that will contain the installation. The installer generates unique Django and MinIO credentials on first installation.

```sh
curl -fsSL -o setup.sh https://raw.githubusercontent.com/Sarfia-786/open-source-jira-plane/main/deploy/selfhost/install.sh
bash setup.sh
```

Choose **Install**, review `plane-app/.env`, then choose **Start**. The installer builds from `plane-app/source`. Choose **Upgrade** to refresh the source and build the updated images. Review `plane-app/variables-upgrade.env` for new settings before starting again. Provide `BRANCH` when invoking the script to install a different branch.

The Linux one-click installer is available under [deploy/1-click](../1-click). It uses `/opt/plane` and builds from the same repository.

## Legacy storage migration

The [migration script](migration-0.13-0.14.sh) is for installations moving from v0.13.2 to v0.14.x. Back up the old installation before running it.

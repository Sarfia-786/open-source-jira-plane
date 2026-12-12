# Deploy on Coolify

Create a Docker Compose application from the [Open Source Jira Plane repository](https://github.com/Sarfia-786/open-source-jira-plane). Select branch `main`, keep the base directory at the repository root, and set the Compose file path to `/deploy/coolify/coolify-docker-compose.yml`.

Coolify builds Web, Space, the backend, and the proxy from the Git checkout. The Compose file's build contexts are relative to its location, so use it with the source checkout.

Assign your domain to the proxy on port `8082`. The web app, API, and Space share that origin. Set `WEB_URL` to the public HTTPS origin. Supply a persistent `SECRET_KEY` for the API and workers. For a new install, generate it once with `openssl rand -hex 32`. Review the database and storage settings before deploying. See the [environment reference](../../ENV_SETUP.md).

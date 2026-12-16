# Open Source Jira Plane

<img src="apps/web/public/plane-logos/blue-without-text.png" alt="" width="64">

Open Source Jira Plane is a self-hosted project management tool for tracking issues, planning cycles, and publishing project boards and roadmaps. The application keeps telemetry and release lookups off unless you configure them.

## Run with Docker Compose

Install Git, Docker Engine or Docker Desktop, and Docker Compose v2.

```sh
git clone --branch main https://github.com/Sarfia-786/open-source-jira-plane.git
cd open-source-jira-plane
cp deploy/selfhost/variables.env .env
```

Review `.env` and set the site URL, Django secret key, and database and storage credentials for your deployment. Build and start the stack from the repository root.

```sh
docker compose -f deploy/selfhost/docker-compose.yml --env-file .env up --build -d
```

Open the configured site URL. The default proxy port is 80. The web app and public Space use the same origin, with Space under `/spaces/`. See the [proxy guide](apps/proxy/README.md) for upstreams, TLS, WebSockets, and health checks.

See the [self-hosting guide](deploy/selfhost/README.md) for the installer and upgrades, the [Coolify guide](deploy/coolify/README.md) for Git-based deployment, and the [environment reference](ENV_SETUP.md) for optional integrations.

## Features

- Track and organize issues with priorities, labels, attachments, and custom views.
- Plan cycles and modules across projects, and manage work in list, board, and calendar views.
- Share public project boards and roadmaps with Space.
- Import from supported tools and connect GitHub when configured.

## Development

Run `bash setup.sh` in the repository root to create the local environment files. Start the development stack with `docker compose -f docker-compose-local.yml up --build -d`. The local Compose file mounts the application source for development.

Web and Space use React 19, React Router 8 and Vite. Use Node.js 24 and Yarn 1.22.19.
Run these checks from the repository root.

```sh
yarn install --frozen-lockfile --non-interactive
node --test packages/navigation/routes.test.mjs
NODE_PATH=apps/web node --test apps/web/tests/*.test.cjs
NEXT_PUBLIC_DEPLOY_WITH_NGINX=1 yarn build --filter=web --filter=space
yarn tsc -p apps/web --noEmit
yarn tsc -p apps/space --noEmit
python3 -m compileall apiserver/plane
```

See [Contributing](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Report bugs in [GitHub issues](https://github.com/Sarfia-786/open-source-jira-plane/issues). For security reports, contact a repository maintainer privately.

## License

The project is distributed under the [GNU Affero General Public License v3.0](LICENSE.txt). It was imported from Plane at upstream commit `1927fdd437ce1f0bdfe67ffa441bc2bc07fcacfe`. Thanks to the Plane authors and contributors.

### Frontend development

After the initial build, run `yarn workspace web dev` and `yarn workspace space dev` in separate terminals.
The dev servers listen on ports 3000 and 4000. Use `NEXT_PUBLIC_API_BASE_URL` for a separate API origin.
Space defaults to `/` locally. Set `NEXT_PUBLIC_DEPLOY_WITH_NGINX=1` when serving it at `/spaces/`.

Page files in each app's `pages` directory are lazy routes. An `index.tsx` file represents its parent path,
and bracketed names like `[projectId]` become dynamic segments. The shared route tests check the page inventory
and URL handling. Update the expected counts when adding pages.

Production builds write `apps/web/dist` and `apps/space/dist`. Serve Web at `/` and the prefixed Space build at
`/spaces/`. Forward `/api/` to Django before applying SPA history fallback. See `apps/proxy/spa-locations.conf` for
deep-link and asset handling. Compose selects the `web` and `space` targets of the root Dockerfile.

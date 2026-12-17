# Environment Variables

​
Environment variables are distributed in various files. Please refer them carefully.

Set up the first administrator at `/god-mode`. See the [God Mode guide](apps/admin/README.md) to change SMTP, OAuth, workspace creation and integration settings at runtime.

## {PROJECT_FOLDER}/.env

File is available in the project root folder​

```
# Database Settings
PGUSER="plane"
PGPASSWORD="plane"
PGHOST="plane-db"
PGDATABASE="plane"
DATABASE_URL=postgresql://${PGUSER}:${PGPASSWORD}@${PGHOST}/${PGDATABASE}
​
# Redis Settings
REDIS_HOST="plane-redis"
REDIS_PORT="6379"
REDIS_URL="redis://${REDIS_HOST}:6379/"
​
# AWS Settings
AWS_REGION=""
AWS_ACCESS_KEY_ID="access-key"
AWS_SECRET_ACCESS_KEY="secret-key"
# Compose builds MinIO from a pinned upstream commit in apps/storage.
AWS_S3_ENDPOINT_URL="http://plane-minio:9000"
# The proxy uses this bucket name for uploads.
AWS_S3_BUCKET_NAME="uploads"
# Maximum file upload limit
FILE_SIZE_LIMIT=5242880
​
# GPT settings
OPENAI_API_BASE="https://api.openai.com/v1" # deprecated
OPENAI_API_KEY="sk-" # deprecated
GPT_ENGINE="gpt-3.5-turbo" # deprecated
​
# set to 1 If using the pre-configured minio setup
USE_MINIO=1
​
# Proxy configuration
NGINX_PORT=80
```

​

## {PROJECT_FOLDER}/web/.env.example

​

```
# Public boards deploy URL
NEXT_PUBLIC_DEPLOY_URL=""
```

If Space is served on a separate domain, set `NEXT_PUBLIC_WEB_URL` in the Space build to point its workspace link to Web.


## {PROJECT_FOLDER}/apiserver/.env

​

```
# Backend
# Debug value for api server use it as 0 for production use
DEBUG=0
​
# Error logs
SENTRY_DSN=""
​
# Database Settings
PGUSER="plane"
PGPASSWORD="plane"
PGHOST="plane-db"
PGDATABASE="plane"
DATABASE_URL=postgresql://${PGUSER}:${PGPASSWORD}@${PGHOST}/${PGDATABASE}
​
# Redis Settings
REDIS_HOST="plane-redis"
REDIS_PORT="6379"
REDIS_URL="redis://${REDIS_HOST}:6379/"
​
# Email Settings
EMAIL_HOST=""
EMAIL_HOST_USER=""
EMAIL_HOST_PASSWORD=""
EMAIL_PORT=587
EMAIL_FROM="Open Source Jira Plane <noreply@example.com>"
EMAIL_USE_TLS="1"
EMAIL_USE_SSL="0"
​
# AWS Settings
AWS_REGION=""
AWS_ACCESS_KEY_ID="access-key"
AWS_SECRET_ACCESS_KEY="secret-key"
# Compose builds MinIO from a pinned upstream commit in apps/storage.
AWS_S3_ENDPOINT_URL="http://plane-minio:9000"
# The proxy uses this bucket name for uploads.
AWS_S3_BUCKET_NAME="uploads"
# Maximum file upload limit
FILE_SIZE_LIMIT=5242880
​
# GPT settings
OPENAI_API_BASE="https://api.openai.com/v1" # deprecated
OPENAI_API_KEY="sk-" # deprecated
GPT_ENGINE="gpt-3.5-turbo" # deprecated
​
# Settings related to Docker
DOCKERIZED=1  # Deprecated

# Github
GITHUB_CLIENT_SECRET="" # OAuth client secret
​
# set to 1 If using the pre-configured minio setup
USE_MINIO=1
​
# Proxy configuration
NGINX_PORT=80
​
​
# SignUps
ENABLE_SIGNUP="1"
​
# Public browser origin for assets, CSRF and email links
WEB_URL="http://localhost"
CORS_ALLOWED_ORIGINS=""
SESSION_COOKIE_AGE=86400
```

## Private uploads

For a new self-hosted installation, run `bash setup.sh --selfhost` from the repository root. For local development, run `bash setup.sh`. Both commands use OpenSSL to generate unique MinIO credentials and preserve existing environment files.

If an existing installation still uses the sample credentials, back up its configuration and rotate the storage credentials together. For bundled MinIO, set `MINIO_ROOT_USER` and `AWS_ACCESS_KEY_ID` to the same value and `MINIO_ROOT_PASSWORD` and `AWS_SECRET_ACCESS_KEY` to the same secret. Generate them with `openssl rand -hex 10` and `openssl rand -hex 20` respectively. For local development keep the AWS values in the root and API environment files in sync. Recreate the storage and application containers together. Keep your Django `SECRET_KEY` unchanged.

Use a dedicated bucket. Set `WEB_URL` to the exact browser origin, including the scheme and any nonstandard port, in the API, migration and worker environments. Serve `/api/assets/` on this origin so image requests can send the Django session cookie. The download route requires a current browser session. Save the asset URL returned by Plane. Following it checks access and redirects to a five-minute download URL. Anyone holding that temporary URL can use it until expiry.

- **Bundled MinIO** uses `USE_MINIO=1` and the internal `AWS_S3_ENDPOINT_URL`. Keep the proxy bucket name in sync with `AWS_S3_BUCKET_NAME`. Set the proxy’s `STORAGE_UPSTREAM` to the same origin as `AWS_S3_ENDPOINT_URL`. The Go proxy restores that host and port when forwarding signed requests. Any additional proxies must preserve the request path and query string. Avoid logging signed queries.
- **AWS S3** uses `USE_MINIO=0`, an empty `AWS_S3_ENDPOINT_URL` and the bucket's `AWS_REGION`. In addition to object access, startup needs permission to check the bucket, read its policy and set Block Public Access. Allow bucket creation if needed and policy removal or replacement when upgrading a formerly public bucket.

Before upgrading, back up the database, bucket and policy. Run the normal migrations with the original Web origin and bucket name to update stored image links. API startup runs `python manage.py create_bucket`, which removes the old anonymous download grants, preserves unrelated named grants and stops on unfamiliar public policies. Resolve any reported custom public grants before restarting. Rebuild the proxy alongside the API.

To verify, open an attachment as an active project member and check that the redirected download succeeds. Request the same object path without its query string in a signed-out browser. The bucket should return HTTP 403.

## Browser sessions and upgrades

Deploy the API, Web and Space together after running `python manage.py migrate`. Existing browser JWTs no longer work. Users must sign in again. Clients using the separate `/api/v1/` API still send `X-Api-Key`.

- Set `WEB_URL` to the exact public origin, including any nonstandard port. Use HTTPS outside local development. An HTTPS origin enables Secure cookies. Keep the API and frontends on the same site for SameSite=Lax cookies. When origins differ, set `CORS_ALLOWED_ORIGINS` to the comma-separated frontend origins and build the clients with `NEXT_PUBLIC_API_BASE_URL`. Never add untrusted sites.
- Production requires a persistent `SECRET_KEY` shared by all API replicas and workers. For a new manual install, generate a private value with `openssl rand -hex 32`. The interactive self-host installer generates one on first install. Back up the key securely. Existing encrypted instance settings depend on it. When replacing a legacy example key, back up the database and arrange to re-encrypt or re-enter those settings before switching keys.
- The database stores sessions. `SESSION_COOKIE_AGE` sets the lifetime in seconds and defaults to 86400. Run `python manage.py clearsessions` regularly to remove expired records. Logout deletes the current session. A password reset invalidates previous logins. A password change keeps only the current session.
- New accounts use `/api/sign-up/`. Signing in with an unknown address no longer creates a user. Invited users should accept the emailed link in the browser they will use for registration. With magic login enabled and SMTP configured, verify the emailed code. Password resets use the configured `WEB_URL` and expire after one hour.

### Browser client contract

1. Send a credentialed `GET /api/auth/csrf/` and keep the returned `csrf_token` in memory. Allow the browser to handle both HttpOnly cookies.
2. Send `X-CSRFToken` on writes, including `POST /api/sign-in/` with `email` and `password`. Include credentials on reads and writes. Use the rotated token returned by login, reset and `POST /api/sign-out/`. The old refresh endpoint has been removed.
3. A missing or expired session on a protected endpoint returns 401. An authorization failure returns 403. Only the explicit `csrf_failed` rejection occurs before the view runs. The shared client can refresh and retry it once for the same account.

### Access checks

Workspace role values remain unchanged. Admin (20) manages settings, invitations and roles. Only the active owner can delete the workspace. Members (15) can create projects and edit project content when their project role allows it. Viewers (10) and Guests (5) cannot administer the workspace or write project content through the project editor permissions. Project administration requires both a project admin grant and an active workspace writer role. A workspace admin is not automatically an instance admin.

To run the regression suite, use a dedicated test database and Redis instance, set `DJANGO_SETTINGS_MODULE=plane.settings.test`, and run `python manage.py test plane.tests.api` from `apiserver`. Email and OAuth calls are mocked.

## Updates​

- Web and Space use the same API origin by default. Set `NEXT_PUBLIC_API_BASE_URL` before building either frontend if your deployment uses a separate API origin.
- The naming convention for containers and images has been updated.
- The plane-worker image will no longer be maintained, as it has been merged with plane-backend.
- The Tiptap pro-extension dependency has been removed, eliminating the need for Tiptap API keys.
- The image name for Plane deployment has been changed to plane-space.


## Optional telemetry and release checks

These integrations are off by default. Set the backend variables in the API and worker environments. Set the `NEXT_PUBLIC_*` variables before building the applicable frontend image.

- **PostHog** requires `POSTHOG_ENABLED=1`, `POSTHOG_API_KEY`, and `POSTHOG_HOST`. The instance admin must also allow usage analytics in God Mode. To enable tracking in Web as well, build it with `NEXT_PUBLIC_POSTHOG_ENABLED=1`. Use an explicit host for your PostHog instance or account.
- **Crisp** requires `NEXT_PUBLIC_CRISP_ID` in the Web build.
- **Sentry** uses `SENTRY_DSN` for Django. For Web and Space, set `NEXT_PUBLIC_ENABLE_SENTRY=1` and provide `NEXT_PUBLIC_SENTRY_DSN` at build time. Next.js server initialization can use a separate `SENTRY_DSN`. Source-map uploads during native builds also require `SENTRY_ORG`, `SENTRY_PROJECT`, and `SENTRY_AUTH_TOKEN`.
- **Scout APM** requires `SCOUT_MONITOR=1` and `SCOUT_KEY` in the Django production environment.
- **GitHub release lookups** require `GITHUB_RELEASES_REPOSITORY` in `owner/repository` format, for example `Sarfia-786/open-source-jira-plane`. Set `GITHUB_ACCESS_TOKEN` only when you need authenticated requests.

## AI writing and summaries

Run `python manage.py migrate` from `apiserver` before starting the updated API.
Keep the same private Django `SECRET_KEY` across workers and restarts. Plane uses it
to encrypt saved provider keys. If it changes, re-enter those keys.

1. In **Workspace settings → AI assistant**, an admin can select OpenAI, Anthropic
   or Gemini, enter an API key and optionally override the suggested model ID.
   Saving replaces the previous provider and key. Test with a short request to
   confirm that your account has access to the model.
2. **Profile → Preferences → AI assistant** sets a personal key for all workspaces.
   The assistant uses the personal setting first, then the current workspace,
   then the existing instance OpenAI configuration (`OPENAI_API_KEY` and
   `GPT_ENGINE`). Remove an override to use the next setting. A failed request
   never sends content to a second provider.
3. In an editable Page or work item, choose **AI** and review the provider,
   account scope and plain text. Edit the content to exclude anything you do
   not want to share. **Write** sends the instructions and content.
   **Summarize** sends a summary request with the content. The provider may
   charge for these requests. Choose **Append** to insert the preview as plain
   text or close the dialog to discard it.

The API limits generation to 20 requests per user per minute, 2,048 characters
of instructions and 50,000 characters of content per request. The model ID must
be a model name without a URL prefix. Allow HTTPS egress to the selected provider's host
(`api.openai.com`, `api.anthropic.com` or `generativelanguage.googleapis.com`).

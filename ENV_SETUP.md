# Environment Variables

​
Environment variables are distributed in various files. Please refer them carefully.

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
# Nginx Configuration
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
# Nginx Configuration
NGINX_PORT=80
​
​
# SignUps
ENABLE_SIGNUP="1"
​
# Email Redirection URL
WEB_URL="http://localhost"
```

## Updates​

- Web and Space use the same API origin by default. Set `NEXT_PUBLIC_API_BASE_URL` before building either frontend if your deployment uses a separate API origin.
- The naming convention for containers and images has been updated.
- The plane-worker image will no longer be maintained, as it has been merged with plane-backend.
- The Tiptap pro-extension dependency has been removed, eliminating the need for Tiptap API keys.
- The image name for Plane deployment has been changed to plane-space.


## Optional telemetry and release checks

These integrations are off by default. Set the backend variables in the API and worker environments. Set the `NEXT_PUBLIC_*` variables before building the applicable frontend image.

- **PostHog** requires `POSTHOG_ENABLED=1`, `POSTHOG_API_KEY`, and `POSTHOG_HOST`. To enable tracking in Web as well, build it with `NEXT_PUBLIC_POSTHOG_ENABLED=1`. Use an explicit host for your PostHog instance or account.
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

# God Mode

Open `/god-mode` on the Web origin. The `@plane/admin` workspace provides the settings screens. Web hosts them using its existing sign-in session and API client. The API and background jobs use the same database and secret key.

## Install or upgrade

1. Build from the repository root with `pnpm install --frozen-lockfile` and `pnpm exec turbo run build --filter=web`. Turbo builds the admin workspace before Web. For local development, run `pnpm --filter @plane/admin dev` to watch admin changes while running Web.
2. Run the normal database migrator before starting this version of the API and workers. For a manual install, run `python manage.py migrate` in `apiserver`. The additive `license.0002` migration distinguishes settings saved in the portal from startup defaults. Keep `SECRET_KEY` stable so existing encrypted credentials can be read.
3. The API startup script runs `register_instance` and `configure_instance`. When starting Django manually, run `python manage.py register_instance local` and `python manage.py configure_instance` after migration. These commands preserve existing settings.
4. On a new installation, keep access private until the first administrator completes setup at `/god-mode`. The first successful registration reserves the admin role. An existing account must provide its current password. After setup, sign in through Web to return to the portal.

## Change settings

| Section | What to do |
| --- | --- |
| General | Check the admin list, name the instance and choose whether to allow usage analytics. PostHog also requires the [operator settings](../../ENV_SETUP.md#optional-telemetry-and-release-checks). |
| Email | Set the SMTP host, port, sender and STARTTLS preference. Enter a username and password together or leave both blank for a trusted relay. Use **Save changes** and then **Check connection** to open and close a connection with the saved settings. This also authenticates when credentials are present. It sends no message. Implicit TLS on port 465 is unsupported. |
| Sign-in and OAuth | For Google Identity Services, register the displayed origin and enter the web client ID. For GitHub, register the displayed callback URL (the Web origin with a trailing slash) and save the client ID and secret together. The provider must return a verified email. Enable email codes after testing SMTP. Disabling public registration still permits invitations. |
| Workspaces | Allow everyone, instance admins only, or a list of verified email addresses. Admins always retain access. Existing memberships are unchanged. |
| Artificial intelligence and Images | Set the OpenAI key and model or the Unsplash access key. |
| Environment | Configure the GitHub app name, Slack client ID and Google mobile client IDs. Infrastructure settings such as the database URL and signing key remain deployment settings. |

Edits apply on the next request or mail job without restarting services. Refresh an existing sign-in tab to see the new providers. The server checks the configured client ID again on sign-in.

- `SKIP_ENV_VAR=1` (default) reads seeded database values. With `SKIP_ENV_VAR=0`, unedited values follow the launch environment. In either mode an explicit save overrides startup values, including a deliberate clear.
- Saved secrets are encrypted. The admin API returns a presence indicator and an empty value. Leave a secret untouched to keep it, type a replacement to rotate it, or select its removal checkbox to clear it. Clear the GitHub client ID as well to disable GitHub. Changing an SMTP destination requires entering the password again or removing it.
- The API validates changes together. If any field fails validation the entire edit is rejected.

## Local verification

Use a disposable PostgreSQL database with Django's test settings. In `apiserver` run the API suite with `python manage.py test plane.tests.test_instance_admin --settings=plane.settings.test`.

The opt-in browser test also requires the Python Playwright package and Chromium. Build Web using same-origin `/api/` URLs, start it locally, then run the following from `apiserver` (adjust the port if needed).

```sh
PLANE_TEST_WEB_URL=http://127.0.0.1:3000 python manage.py test plane.tests.test_instance_portal --settings=plane.settings.test
```

Set `CHROMIUM_PATH` to use an installed Chromium binary. The test routes API requests to a Django test server, blocks third-party browser requests and uses a loopback SMTP relay. Provider exchange tests use simulated responses. Live provider credentials and email delivery are outside this test.

const dsn = import.meta.env.NEXT_PUBLIC_SENTRY_DSN?.trim();
const sentry = import.meta.env.NEXT_PUBLIC_ENABLE_SENTRY === "1" && dsn
  ? import("@sentry/react").then((sdk) => {
      sdk.init({ dsn, environment: import.meta.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT || import.meta.env.MODE });
      return sdk;
    })
  : undefined;

export function reportError(error: unknown) {
  if (sentry) void sentry.then((sdk) => sdk.captureException(error));
  else console.error(error);
}

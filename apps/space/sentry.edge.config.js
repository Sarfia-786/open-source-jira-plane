import * as Sentry from "@sentry/nextjs";

const dsn = (process.env.SENTRY_DSN ?? process.env.NEXT_PUBLIC_SENTRY_DSN)?.trim();
if (process.env.NEXT_PUBLIC_ENABLE_SENTRY === "1" && dsn) {
  Sentry.init({
    dsn,
    environment: process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT || "development",
    tracesSampleRate: 1.0,
  });
}

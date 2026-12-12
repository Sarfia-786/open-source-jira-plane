/** @type {import('next').NextConfig} */
require("dotenv").config({ path: ".env" });
process.env.NEXT_TELEMETRY_DISABLED = "1";

const nextConfig = {
  transpilePackages: ["@plane/session"],
  async headers() {
    return [
      {
        source: "/",
        headers: [{ key: "X-Frame-Options", value: "SAMEORIGIN" }],
      },
    ];
  },
  basePath: process.env.NEXT_PUBLIC_DEPLOY_WITH_NGINX === "1" ? "/spaces" : "",
  reactStrictMode: false,
  swcMinify: true,
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "**",
      },
    ],
    unoptimized: true,
  },
  output: "standalone",
};

const sentryDsn = process.env.SENTRY_DSN ?? process.env.NEXT_PUBLIC_SENTRY_DSN;
const sentryEnabled =
  process.env.NEXT_PUBLIC_ENABLE_SENTRY === "1" &&
  (sentryDsn?.trim() || process.env.NEXT_PUBLIC_SENTRY_DSN?.trim());

if (sentryEnabled) {
  const { withSentryConfig } = require("@sentry/nextjs");
  const uploadSourceMaps = Boolean(process.env.SENTRY_AUTH_TOKEN && process.env.SENTRY_ORG && process.env.SENTRY_PROJECT);

  module.exports = withSentryConfig(nextConfig, { silent: true, telemetry: false }, {
    hideSourceMaps: true,
    disableServerWebpackPlugin: !uploadSourceMaps,
    disableClientWebpackPlugin: !uploadSourceMaps,
  });
} else {
  module.exports = nextConfig;
}

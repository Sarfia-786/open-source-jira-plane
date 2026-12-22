import { resolve } from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export function frontend(app: "web" | "space") {
  const root = import.meta.dirname + "/" + app;
  const port = app === "web" ? 3000 : 4000;
  const headers = { "X-Frame-Options": "SAMEORIGIN" };
  return defineConfig(({ mode }) => {
    const env = loadEnv(mode, root, "NEXT_PUBLIC_");
    return {
      root,
      base: app === "space" && env.NEXT_PUBLIC_DEPLOY_WITH_NGINX === "1" ? "/spaces/" : "/",
      envPrefix: "NEXT_PUBLIC_",
      plugins: [react()],
      // Keep route-specific modules lazy and preserve initialization order when
      // splitting the shared editors and dashboard dependencies across chunks.
      build: {
        rolldownOptions: {
          output: {
            strictExecutionOrder: true,
            codeSplitting: {
              groups: [
                {
                  name: "vendor",
                  test: /node_modules/,
                  entriesAware: true,
                  entriesAwareMergeThreshold: 48_000,
                  maxSize: 535_000,
                  includeDependenciesRecursively: false,
                },
                {
                  name: "workspace",
                  test: /\/(apps|packages)\//,
                  entriesAware: true,
                  entriesAwareMergeThreshold: 48_000,
                  minSize: 80_000,
                  maxSize: 535_000,
                  includeDependenciesRecursively: false,
                },
              ],
            },
          },
        },
      },
      server: { port, strictPort: true, headers },
      preview: { port, strictPort: true, headers },
      resolve: {
        alias: Object.fromEntries(
          ["components", "constants", "contexts", "helpers", "hooks", "layouts", "lib", "services", "store", "styles", "types", "package.json"]
            .map((name) => [name, resolve(root, name)])
        ),
        dedupe: ["react", "react-dom", "react-router"],
      },
    };
  });
}

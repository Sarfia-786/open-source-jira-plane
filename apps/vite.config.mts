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
